"""
Scene generation service
Handles creation and rendering of dungeons, forests, camps, villages
"""
import random
import time
import secrets
from pathlib import Path
from typing import Tuple, Any

import matplotlib
matplotlib.use('Agg')  # Non-interactive backend for server

from donjuan import (
    Dungeon, DungeonRandomizer, DungeonExporter,
    ForestScene, ForestRandomizer, ForestRenderer, ForestExporter,
    CampScene, CampRandomizer, CampRenderer, CampExporter,
    VillageScene, VillageRandomizer, VillageRenderer, VillageExporter,
    HexGrid, SquareGrid, HexRenderer, Renderer, TexturedRenderer,
    Randomizer, RoomSizeRandomizer,
)

from api.schemas import GenerateRequest


class SessionManager:
    """Manages generated scenes and their metadata"""

    def __init__(self, temp_dir: Path):
        self.temp_dir = temp_dir
        self.sessions = {}

    def create_session(self) -> str:
        session_id = secrets.token_urlsafe(16)
        self.sessions[session_id] = {
            'created_at': time.time(),
            'scene': None,
            'dungeon': None,
            'renderer': None,
            'params': None,
            'seed': None,
        }
        return session_id

    def get_session(self, session_id: str) -> dict:
        return self.sessions.get(session_id)

    def save_session(self, session_id: str, scene, renderer, params: dict, seed: int, dungeon=None):
        if session_id in self.sessions:
            self.sessions[session_id].update({
                'scene': scene,
                'dungeon': dungeon,
                'renderer': renderer,
                'params': params,
                'seed': seed,
            })

    def cleanup_old_sessions(self, max_age: int = 3600):
        now = time.time()
        expired = [
            sid for sid, data in self.sessions.items()
            if now - data['created_at'] > max_age
        ]
        for sid in expired:
            # Remove image file too
            img_path = self.temp_dir / f"{sid}.png"
            if img_path.exists():
                img_path.unlink()
            del self.sessions[sid]


class SceneGenerator:
    """Main scene generation class"""

    def __init__(self, temp_dir: Path):
        self.temp_dir = temp_dir
        self.session_manager = SessionManager(temp_dir)

    def generate(self, params: GenerateRequest) -> Tuple[str, dict]:
        """
        Generate a scene based on parameters.
        Returns (session_id, stats_dict)
        """
        session_id = self.session_manager.create_session()

        seed = params.seed if params.seed is not None else random.randint(0, 999_999)
        Randomizer.seed(seed)

        t0 = time.perf_counter()

        if params.scene_type == "Dungeon":
            scene, renderer, stats = self._generate_dungeon(params)
        elif params.scene_type == "Forest":
            scene, renderer, stats = self._generate_forest(params)
        elif params.scene_type == "Camp":
            scene, renderer, stats = self._generate_camp(params)
        elif params.scene_type == "Village":
            scene, renderer, stats = self._generate_village(params)
        else:
            raise ValueError(f"Неизвестный тип сцены: {params.scene_type}")

        elapsed_ms = (time.perf_counter() - t0) * 1000

        # Render to file
        image_filename = f"{session_id}.png"
        image_path = self.temp_dir / image_filename

        fig, _ax = renderer.render(scene, save=False)

        if hasattr(renderer, '_last_image') and renderer._last_image is not None:
            renderer._last_image.save(str(image_path))
        else:
            # ``pad_inches=0`` keeps the PNG aligned exactly with the grid,
            # which the browser edit overlay relies on for click mapping.
            fig.savefig(str(image_path), bbox_inches='tight', pad_inches=0, dpi=200)

        import matplotlib.pyplot as plt
        plt.close(fig)

        # Save session
        dungeon = scene if params.scene_type == "Dungeon" else None
        self.session_manager.save_session(
            session_id, scene, renderer, params.model_dump(), seed, dungeon=dungeon
        )

        stats['elapsed_ms'] = round(elapsed_ms, 1)
        stats['seed'] = seed

        return session_id, stats

    def rerender(self, session_id: str) -> bool:
        """Re-render the scene (after editing). Returns True on success."""
        session = self.session_manager.get_session(session_id)
        if session is None or session['scene'] is None:
            return False

        scene = session['scene']
        renderer = session['renderer']

        image_path = self.temp_dir / f"{session_id}.png"

        fig, _ax = renderer.render(scene, save=False)

        if hasattr(renderer, '_last_image') and renderer._last_image is not None:
            renderer._last_image.save(str(image_path))
        else:
            # ``pad_inches=0`` keeps the PNG aligned exactly with the grid,
            # which the browser edit overlay relies on for click mapping.
            fig.savefig(str(image_path), bbox_inches='tight', pad_inches=0, dpi=200)

        import matplotlib.pyplot as plt
        plt.close(fig)

        return True

    def export_foundry(self, session_id: str, scene_name: str) -> Tuple[str, str]:
        """
        Export scene as FoundryVTT bundle.
        Returns (image_path, json_path)
        """
        session = self.session_manager.get_session(session_id)
        if session is None or session['scene'] is None:
            raise ValueError("Сессия не найдена или сцена не сгенерирована")

        scene = session['scene']
        params = session['params']
        scene_type = params.get('scene_type', 'Dungeon')

        export_dir = self.temp_dir / f"export_{session_id}"
        export_dir.mkdir(exist_ok=True)

        if scene_type == "Dungeon":
            exporter = DungeonExporter(
                tile_size=100,
                pack=params.get('pack', 'stone'),
                wall_shadows=params.get('wall_shadows', True),
                torchlight=params.get('torchlight', True),
                moss_and_cracks=params.get('moss_and_cracks', True),
                pillars=params.get('pillars', True),
                wall_lines=params.get('wall_lines', True),
                add_lights=True,
            )
            dungeon = session.get('dungeon') or scene
            img_path, json_path = exporter.export(dungeon, str(export_dir), scene_name=scene_name)
        elif scene_type == "Forest":
            exporter = ForestExporter(tile_size=100)
            img_path, json_path = exporter.export(scene, str(export_dir), scene_name=scene_name)
        elif scene_type == "Camp":
            exporter = CampExporter(tile_size=100)
            img_path, json_path = exporter.export(scene, str(export_dir), scene_name=scene_name)
        elif scene_type == "Village":
            exporter = VillageExporter(tile_size=100)
            img_path, json_path = exporter.export(scene, str(export_dir), scene_name=scene_name)
        else:
            raise ValueError(f"Экспорт не поддерживается для {scene_type}")

        return img_path, json_path

    def get_foundry_overlay_data(self, session_id: str) -> dict:
        """Get walls and lights data for Foundry overlay preview"""
        session = self.session_manager.get_session(session_id)
        if session is None or session['scene'] is None:
            return {'walls': [], 'lights': []}

        scene = session['scene']
        params = session['params']
        scene_type = params.get('scene_type', 'Dungeon')

        tile_size = 48
        if hasattr(session['renderer'], 'tile_size'):
            tile_size = session['renderer'].tile_size

        try:
            if scene_type == "Dungeon":
                exporter = DungeonExporter(tile_size=tile_size)
                dungeon = session.get('dungeon') or scene
                walls = exporter._build_walls(dungeon)
                lights = exporter._build_lights(dungeon)
            elif scene_type == "Forest":
                exporter = ForestExporter(tile_size=tile_size)
                walls = exporter._build_walls(scene)
                lights = []
            elif scene_type == "Camp":
                exporter = CampExporter(tile_size=tile_size)
                walls = exporter._build_walls(scene)
                lights = exporter._build_lights(scene)
            elif scene_type == "Village":
                exporter = VillageExporter(tile_size=tile_size)
                walls = exporter._build_walls(scene)
                lights = exporter._build_lights(scene)
            else:
                return {'walls': [], 'lights': []}
        except Exception:
            return {'walls': [], 'lights': []}

        return {
            'walls': walls,
            'lights': lights,
            'tile_size': tile_size,
        }

    # ── Private generators ──────────────────────────────────────────────

    def _generate_dungeon(self, params: GenerateRequest) -> Tuple[Any, Any, dict]:
        if params.grid_type == "Square":
            grid = SquareGrid(params.n_rows, params.n_cols)
        else:
            grid = HexGrid(params.n_rows, params.n_cols)

        dungeon = Dungeon(grid=grid)

        room_rng = RoomSizeRandomizer(
            min_size=params.min_size,
            max_size=params.max_size,
            cell_type=grid.cell_type,
        )

        dungeon_rng = DungeonRandomizer(
            room_size_randomizer=room_rng,
            max_num_rooms=params.max_rooms,
            door_probability=params.door_probability,
        )

        dungeon_rng.randomize_dungeon(dungeon)

        if params.grid_type == "Square" and params.render_style == "Textured":
            renderer = TexturedRenderer(
                tile_size=48,
                wall_shadows=params.wall_shadows,
                torchlight=params.torchlight,
                moss_and_cracks=params.moss_and_cracks,
                pillars=params.pillars,
                wall_lines=params.wall_lines,
                pack=params.pack,
            )
        elif params.grid_type == "Square":
            renderer = Renderer(scale=0.5)
        else:
            renderer = HexRenderer(scale=0.35)

        stats = {
            'scene_type': 'Dungeon',
            'rooms': len(dungeon.rooms),
            'hallways': len(dungeon.hallways),
            'grid_size': f"{params.n_rows}×{params.n_cols}",
        }

        return dungeon, renderer, stats

    def _generate_forest(self, params: GenerateRequest) -> Tuple[Any, Any, dict]:
        scene = ForestScene(
            n_rows=params.n_rows,
            n_cols=params.n_cols,
        )
        rng = ForestRandomizer(
            tree_density=params.tree_density,
            undergrowth_density=params.undergrowth_density,
            min_tree_spacing=params.min_tree_spacing,
        )
        rng.randomize(scene)
        renderer = ForestRenderer(tile_size=48)

        stats = {
            'scene_type': 'Forest',
            'trees': len(scene.trees),
            'undergrowth': len(scene.undergrowth),
            'grid_size': f"{params.n_rows}×{params.n_cols}",
        }

        return scene, renderer, stats

    def _generate_camp(self, params: GenerateRequest) -> Tuple[Any, Any, dict]:
        scene = CampScene(
            n_rows=params.n_rows,
            n_cols=params.n_cols,
        )
        rng = CampRandomizer(
            n_fires=params.n_fires,
            n_tents=params.n_tents,
            camp_radius=params.camp_radius,
            perimeter_tree_density=params.perimeter_tree_density,
        )
        rng.randomize(scene)
        renderer = CampRenderer(tile_size=48)

        stats = {
            'scene_type': 'Camp',
            'fires': len(scene.fires),
            'tents': len(scene.tents),
            'trees': len(scene.trees),
            'grid_size': f"{params.n_rows}×{params.n_cols}",
        }

        return scene, renderer, stats

    def _generate_village(self, params: GenerateRequest) -> Tuple[Any, Any, dict]:
        scene = VillageScene(
            n_rows=params.n_rows,
            n_cols=params.n_cols,
        )
        rng = VillageRandomizer(
            n_buildings=params.n_buildings,
            min_building_size=params.min_building_size,
            max_building_size=params.max_building_size,
            tree_density=params.tree_density,
            road_branchiness=params.road_branchiness,
        )
        rng.randomize(scene)
        renderer = VillageRenderer(tile_size=48)

        stats = {
            'scene_type': 'Village',
            'buildings': len(scene.buildings),
            'roads': len(scene.roads),
            'trees': len(scene.trees),
            'grid_size': f"{params.n_rows}×{params.n_cols}",
        }

        return scene, renderer, stats