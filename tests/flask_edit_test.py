"""Integration coverage for desktop-style browser editing and undo."""
import pytest

from api import routes
from app import app
from services.generator import SceneGenerator
from donjuan.core.room import Room
from donjuan.core.hallway import Hallway
from donjuan.village.scene import VillageScene
from donjuan.dungeon.dungeon import Dungeon
from donjuan.core.grid import SquareGrid
from services.editor import apply_edit, undo_edit, EditError


@pytest.fixture
def client(tmp_path, monkeypatch):
    generator = SceneGenerator(tmp_path)
    monkeypatch.setattr(routes, '_generator', generator)
    app.config['TESTING'] = True
    return app.test_client(), generator


def make_session(generator, scene, kind):
    sid = generator.session_manager.create_session()
    generator.session_manager.save_session(sid, scene, None,
        {'scene_type': kind, 'grid_type': 'Square'}, 1, dungeon=scene if kind == 'Dungeon' else None)
    return sid, generator.session_manager.get_session(sid)


def test_dungeon_paint_clears_door_and_undo_restores_kind(client):
    _, generator = client
    scene = Dungeon(grid=SquareGrid(5, 5))
    _, session = make_session(generator, scene, 'Dungeon')
    # Pick an interior edge and make both adjacent cells open.
    edge = scene.grid.cells[2][2].edges[3]
    edge.cell1.filled = False
    edge.cell2.filled = False
    apply_edit(session, action='door', row=2, col=2, edge_index=3)
    apply_edit(session, action='door', row=2, col=2, edge_index=3)
    assert edge.door_kind == 'locked'
    apply_edit(session, action='paint', cells=[(2, 2)])
    assert scene.grid.cells[2][2].filled
    assert not edge.has_door
    assert undo_edit(session) == 2
    restored = session['scene'].grid.cells[2][2]
    assert not restored.filled
    assert restored.edges[3].door_kind == 'locked'
    undo_edit(session)
    assert session['scene'].grid.cells[2][2].edges[3].door_kind == 'normal'


def test_village_stroke_theme_entrances_and_undo(client):
    _, generator = client
    scene = VillageScene(6, 6)
    _, session = make_session(generator, scene, 'Village')
    apply_edit(session, action='paint', cells=[(2, 2), (2, 3)], tool='building', theme='crypt')
    assert len(scene.buildings) == 1
    assert isinstance(scene.grid.cells[2][2].space, Room)
    assert scene.grid.cells[2][2].space is scene.grid.cells[2][3].space
    assert scene.grid.cells[2][2].space.theme == 'crypt'
    apply_edit(session, action='paint', cells=[(3, 2)], tool='road')
    assert isinstance(scene.grid.cells[3][2].space, Hallway)
    apply_edit(session, action='door', row=2, col=2, edge_index=2)
    assert scene.building_entrances
    apply_edit(session, action='paint', cells=[(2, 2), (2, 3)], tool='erase')
    assert not scene.buildings
    undo_edit(session)
    assert len(session['scene'].buildings) == 1
    assert session['scene'].building_entrances
    with pytest.raises(EditError):
        apply_edit(session, action='door', row=0, col=0, edge_index=0)


def test_api_rejects_invalid_actions_without_history(client, monkeypatch):
    http, generator = client
    scene = VillageScene(5, 5)
    sid, session = make_session(generator, scene, 'Village')
    monkeypatch.setattr(generator, 'rerender', lambda _: True)
    bad = http.post('/api/edit/action', json={'session_id': sid, 'action': 'paint',
                  'cells': [[-1, 0]], 'tool': 'building'})
    assert bad.status_code == 400
    assert session.get('edit_history') is None
    assert http.post('/api/edit/undo', json={'session_id': sid}).status_code == 400
    ok = http.post('/api/edit/action', json={'session_id': sid, 'action': 'paint',
                   'cells': [[2, 2]], 'tool': 'tree'})
    assert ok.json['undo_depth'] == 1
    assert http.post('/api/edit/undo', json={'session_id': sid}).json['undo_depth'] == 0
    assert not session['scene'].trees
