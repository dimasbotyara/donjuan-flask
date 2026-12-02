"""Regression coverage for feature parity between the web UI and the desktop GUI."""
from pathlib import Path

import pytest
from PIL import Image
from pydantic import ValidationError

from api import routes
from api.schemas import GenerateRequest
from app import app
from donjuan import PACK_NAMES
from services.generator import SceneGenerator


@pytest.fixture
def client(tmp_path, monkeypatch):
    generator = SceneGenerator(tmp_path)
    monkeypatch.setattr(routes, "_generator", generator)
    app.config["TESTING"] = True
    return app.test_client(), generator, tmp_path


def test_camp_radius_is_a_fraction_and_places_tents(client):
    http, _, _ = client
    response = http.post(
        "/api/generate",
        json={
            "scene_type": "Camp",
            "n_rows": 20,
            "n_cols": 20,
            "n_fires": 2,
            "n_tents": 6,
            "camp_radius": 0.4,
            "seed": 7,
        },
    )
    body = response.get_json()
    assert response.status_code == 200 and body["success"], body
    assert body["stats"]["fires"] == 2
    assert body["stats"]["tents"] > 0
    assert body["stats"]["tents"] <= 6

    # The old web UI sent an integer radius (e.g. 8), which CampRandomizer
    # interpreted as eight grid half-widths and silently produced zero tents.
    assert GenerateRequest(camp_radius=0.4).camp_radius == 0.4
    with pytest.raises(ValidationError):
        GenerateRequest(camp_radius=8)


def test_texture_pack_options_match_renderer(client):
    http, _, _ = client
    page = http.get("/").get_data(as_text=True)
    for pack in PACK_NAMES:
        assert f'value="{pack}"' in page
    for stale in ("ice", "dirt"):
        assert f'value="{stale}"' not in page

    for pack in PACK_NAMES:
        assert GenerateRequest(pack=pack).pack == pack

    bad = http.post("/api/generate", json={"scene_type": "Dungeon", "pack": "ice"})
    assert bad.status_code == 422
    assert "Unknown texture pack" in bad.get_json()["details"][0]

    cave = http.post(
        "/api/generate",
        json={"scene_type": "Dungeon", "pack": "cave", "seed": 3},
    )
    assert cave.status_code == 200 and cave.get_json()["success"]


def test_simple_rendered_dungeon_is_editable_and_aligned(client):
    http, generator, temp_dir = client
    body = http.post(
        "/api/generate",
        json={
            "scene_type": "Dungeon",
            "grid_type": "Square",
            "render_style": "Simple",
            "n_rows": 8,
            "n_cols": 12,
            "seed": 5,
        },
    ).get_json()
    assert body["success"], body
    session_id = body["session_id"]

    def assert_grid_aligned():
        image = Image.open(Path(temp_dir) / f"{session_id}.png")
        width, height = image.size
        # The PNG must be cropped exactly to the grid: the browser edit overlay
        # maps clicks by stretching the image over generatedCols × generatedRows.
        assert abs(width / height - 12 / 8) < 0.02

        # Cell centres in the browser's coordinate mapping must match the cells
        # the renderer drew (the plain renderer has no padding).
        scene = generator.session_manager.get_session(session_id)["scene"]
        grey = image.convert("L")
        for row in range(8):
            for col in range(12):
                px = grey.getpixel((int((col + 0.5) / 12 * width),
                                    int((row + 0.5) / 8 * height)))
                expected = 0 if scene.grid.cells[row][col].filled else 255
                assert abs(px - expected) <= 40

    assert_grid_aligned()

    edit = http.post(
        "/api/edit/action",
        json={
            "session_id": session_id,
            "action": "paint",
            "cells": [[2, 2], [2, 3]],
        },
    )
    assert edit.status_code == 200 and edit.get_json()["success"], edit.get_json()
    assert edit.get_json()["undo_depth"] == 1
    assert_grid_aligned()

    undo = http.post("/api/edit/undo", json={"session_id": session_id})
    assert undo.get_json()["success"]


def test_generated_dungeon_theme_and_paint_undo(client):
    """Undo must restore space membership/themes on generated (larger) scenes."""
    http, generator, _ = client
    body = http.post(
        "/api/generate",
        json={
            "scene_type": "Dungeon",
            "grid_type": "Square",
            "n_rows": 20,
            "n_cols": 20,
            "seed": 11,
        },
    ).get_json()
    session_id = body["session_id"]
    scene = generator.session_manager.get_session(session_id)["scene"]

    room = next(iter(scene.rooms.values()))
    cell = next(iter(room.cells))
    old_theme = room.theme
    new_theme = "crypt" if old_theme != "crypt" else "treasury"

    edit = http.post(
        "/api/edit/action",
        json={
            "session_id": session_id,
            "action": "theme",
            "row": cell.y,
            "col": cell.x,
            "theme": new_theme,
        },
    )
    assert edit.get_json()["success"], edit.get_json()
    assert room.theme == new_theme

    undo = http.post("/api/edit/undo", json={"session_id": session_id})
    assert undo.get_json()["success"]
    assert room.theme == old_theme
    assert cell.space is room

    # A paint stroke over a room cell removes it from the room; undo restores it.
    paint = http.post(
        "/api/edit/action",
        json={"session_id": session_id, "action": "paint", "cells": [[cell.y, cell.x]]},
    )
    assert paint.get_json()["success"], paint.get_json()
    assert cell.filled and cell.space is None

    http.post("/api/edit/undo", json={"session_id": session_id})
    assert not cell.filled and cell.space is room and cell in room.cells
