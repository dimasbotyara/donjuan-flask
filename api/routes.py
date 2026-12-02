"""
Flask API routes for dungeon generation, export, and editing
"""
import os
import shutil
from pathlib import Path

from flask import Blueprint, jsonify, request, send_file, current_app
from pydantic import ValidationError

from api.schemas import GenerateRequest, EditCellRequest, EditWallRequest, ExportRequest
from services.generator import SceneGenerator

api_bp = Blueprint('api', __name__)

# Global generator instance — initialized on first request
_generator = None


def get_generator() -> SceneGenerator:
    global _generator
    if _generator is None:
        temp_dir = Path(current_app.root_path) / 'static' / 'temp'
        temp_dir.mkdir(parents=True, exist_ok=True)
        _generator = SceneGenerator(temp_dir)
    return _generator


@api_bp.route('/generate', methods=['POST'])
def generate():
    """Generate a new scene"""
    try:
        data = request.get_json()
        if data is None:
            return jsonify({'success': False, 'error': 'Нет данных в запросе'}), 400

        params = GenerateRequest(**data)
    except ValidationError as e:
        errors = []
        for err in e.errors():
            field = ' → '.join(str(x) for x in err['loc'])
            errors.append(f"{field}: {err['msg']}")
        return jsonify({
            'success': False,
            'error': 'Ошибка валидации',
            'details': errors,
        }), 422
    except Exception as e:
        return jsonify({'success': False, 'error': str(e)}), 400

    try:
        generator = get_generator()
        session_id, stats = generator.generate(params)

        return jsonify({
            'success': True,
            'session_id': session_id,
            'image_url': f'/static/temp/{session_id}.png',
            'seed': stats['seed'],
            'stats': stats,
            'elapsed_ms': stats['elapsed_ms'],
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': f'Ошибка генерации: {str(e)}'}), 500


@api_bp.route('/export', methods=['POST'])
def export_foundry():
    """Export scene as FoundryVTT bundle"""
    try:
        data = request.get_json()
        if data is None:
            return jsonify({'success': False, 'error': 'Нет данных в запросе'}), 400

        req = ExportRequest(**data)
    except ValidationError as e:
        return jsonify({'success': False, 'error': str(e)}), 422

    try:
        generator = get_generator()
        img_path, json_path = generator.export_foundry(req.session_id, req.scene_name)

        # Create a zip archive for download
        export_dir = Path(img_path).parent
        zip_base = Path(generator.temp_dir) / f"foundry_{req.session_id}"
        zip_path = shutil.make_archive(str(zip_base), 'zip', str(export_dir))

        return jsonify({
            'success': True,
            'download_url': f'/api/download/foundry_{req.session_id}.zip',
        })
    except Exception as e:
        import traceback
        traceback.print_exc()
        return jsonify({'success': False, 'error': f'Ошибка экспорта: {str(e)}'}), 500


@api_bp.route('/download/<filename>')
def download_file(filename):
    """Download a generated file"""
    temp_dir = Path(current_app.root_path) / 'static' / 'temp'
    file_path = temp_dir / filename

    if not file_path.exists():
        return jsonify({'error': 'Файл не найден'}), 404

    return send_file(str(file_path), as_attachment=True)


@api_bp.route('/overlay/<session_id>')
def foundry_overlay(session_id):
    """Get Foundry overlay data (walls and lights) for preview"""
    generator = get_generator()
    data = generator.get_foundry_overlay_data(session_id)
    return jsonify(data)


@api_bp.route('/edit/cell', methods=['POST'])
def edit_cell():
    """Edit a single cell (toggle fill, change theme)"""
    try:
        data = request.get_json()
        req = EditCellRequest(**data)
    except (ValidationError, Exception) as e:
        return jsonify({'success': False, 'error': str(e)}), 422

    generator = get_generator()
    session = generator.session_manager.get_session(req.session_id)
    if session is None or session['scene'] is None:
        return jsonify({'success': False, 'error': 'Сессия не найдена'}), 404

    scene = session['scene']
    grid = scene.grid

    if req.cell_y < 0 or req.cell_y >= grid.n_rows or req.cell_x < 0 or req.cell_x >= grid.n_cols:
        return jsonify({'success': False, 'error': 'Координаты вне сетки'}), 400

    cell = grid.cells[req.cell_y][req.cell_x]

    if req.action == "toggle_fill":
        cell.filled = not cell.filled
    elif req.action == "set_theme":
        if hasattr(cell, 'space') and cell.space is not None and hasattr(cell.space, 'theme'):
            cell.space.theme = req.theme or "default"

    # Re-render
    success = generator.rerender(req.session_id)
    if not success:
        return jsonify({'success': False, 'error': 'Ошибка перерисовки'}), 500

    return jsonify({
        'success': True,
        'image_url': f'/static/temp/{req.session_id}.png',
        'cell': {
            'y': req.cell_y,
            'x': req.cell_x,
            'filled': cell.filled,
        },
    })


@api_bp.route('/edit/wall', methods=['POST'])
def edit_wall():
    """Edit a wall/door on a cell edge"""
    try:
        data = request.get_json()
        req = EditWallRequest(**data)
    except (ValidationError, Exception) as e:
        return jsonify({'success': False, 'error': str(e)}), 422

    generator = get_generator()
    session = generator.session_manager.get_session(req.session_id)
    if session is None or session['scene'] is None:
        return jsonify({'success': False, 'error': 'Сессия не найдена'}), 404

    scene = session['scene']
    grid = scene.grid

    if req.cell_y < 0 or req.cell_y >= grid.n_rows or req.cell_x < 0 or req.cell_x >= grid.n_cols:
        return jsonify({'success': False, 'error': 'Координаты вне сетки'}), 400

    cell = grid.cells[req.cell_y][req.cell_x]
    edges = cell.edges

    if req.edge_index < 0 or req.edge_index >= len(edges):
        return jsonify({'success': False, 'error': 'Неверный индекс грани'}), 400

    edge = edges[req.edge_index]

    if req.action == "toggle_door":
        if edge.has_door:
            edge.clear_door()
        else:
            edge.set_door()
    elif req.action == "cycle_door":
        edge.cycle_door_kind()
    elif req.action == "toggle_wall":
        if edge.wall_kind:
            edge.wall_kind = None
        else:
            from donjuan.core.edge import WALL_KIND_SOLID
            edge.wall_kind = WALL_KIND_SOLID
    elif req.action == "set_wall_kind":
        edge.wall_kind = req.wall_kind

    # Re-render
    success = generator.rerender(req.session_id)
    if not success:
        return jsonify({'success': False, 'error': 'Ошибка перерисовки'}), 500

    return jsonify({
        'success': True,
        'image_url': f'/static/temp/{req.session_id}.png',
        'edge': {
            'cell_y': req.cell_y,
            'cell_x': req.cell_x,
            'edge_index': req.edge_index,
            'has_door': edge.has_door,
            'door_kind': edge.door_kind,
            'wall_kind': edge.wall_kind,
        },
    })


@api_bp.route('/session/<session_id>')
def session_info(session_id):
    """Get info about a session"""
    generator = get_generator()
    session = generator.session_manager.get_session(session_id)
    if session is None:
        return jsonify({'error': 'Сессия не найдена'}), 404

    return jsonify({
        'session_id': session_id,
        'seed': session['seed'],
        'params': session['params'],
        'has_scene': session['scene'] is not None,
        'image_url': f'/static/temp/{session_id}.png',
        'undo_depth': len(session.get('edit_history', [])),
    })

@api_bp.route('/edit/action', methods=['POST'])
def edit_action():
    """Apply one desktop-style edit stroke and record a reversible snapshot."""
    from api.schemas import EditActionRequest
    from services.editor import apply_edit, EditError
    try:
        req = EditActionRequest.model_validate(request.get_json())
    except ValidationError as e:
        return jsonify({'success': False, 'error': str(e)}), 422
    session = get_generator().session_manager.get_session(req.session_id)
    if session is None or session['scene'] is None:
        return jsonify({'success': False, 'error': 'Сессия не найдена'}), 404
    try:
        depth = apply_edit(session, action=req.action, cells=req.cells, row=req.row,
                           col=req.col, edge_index=req.edge_index, theme=req.theme,
                           tool=req.tool)
        get_generator().rerender(req.session_id)
    except (EditError, TypeError, ValueError) as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    return jsonify({'success': True, 'image_url': f'/static/temp/{req.session_id}.png',
                    'undo_depth': depth})


@api_bp.route('/edit/undo', methods=['POST'])
def edit_undo():
    from api.schemas import UndoRequest
    from services.editor import undo_edit, EditError
    try:
        req = UndoRequest.model_validate(request.get_json())
    except ValidationError as e:
        return jsonify({'success': False, 'error': str(e)}), 422
    session = get_generator().session_manager.get_session(req.session_id)
    if session is None or session['scene'] is None:
        return jsonify({'success': False, 'error': 'Сессия не найдена'}), 404
    try:
        depth = undo_edit(session)
        get_generator().rerender(req.session_id)
    except EditError as e:
        return jsonify({'success': False, 'error': str(e)}), 400
    return jsonify({'success': True, 'image_url': f'/static/temp/{req.session_id}.png',
                    'undo_depth': depth})
