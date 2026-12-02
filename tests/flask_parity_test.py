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


def test_web_defaults_match_desktop_gui(client):
    """The HTML controls and the API schema start from the GUI's defaults."""
    import re

    http, _, _ = client
    page = http.get("/").get_data(as_text=True)

    def attr(input_id, name):
        tag = re.search(rf'<input[^>]*id="{input_id}"[^>]*>', page)
        assert tag, f"input #{input_id} not found"
        match = re.search(rf'{name}="([^"]*)"', tag.group(0))
        assert match, f"{name} missing on #{input_id}"
        return match.group(1)

    # Grid + dungeon (gui/widgets.py: rows/cols 20, min/max room 2/4,
    # 10 rooms, 100 % doors, textured renderer).
    assert (attr("nRows", "value"), attr("nRows", "min"), attr("nRows", "max")) == ("20", "5", "100")
    assert (attr("nCols", "value"), attr("nCols", "min"), attr("nCols", "max")) == ("20", "5", "100")
    assert (attr("minSize", "value"), attr("minSize", "min"), attr("minSize", "max")) == ("2", "1", "20")
    assert (attr("maxSize", "value"), attr("maxSize", "min"), attr("maxSize", "max")) == ("4", "1", "20")
    assert attr("maxRooms", "value") == "10"
    assert attr("doorProb", "value") == "1.0"
    assert '<option value="Textured">Текстурный</option>' in page
    assert '<option value="Simple">Сетка</option>' in page

    # Forest: 8 % trees, 12 % undergrowth, spacing 2.
    assert (attr("treeDensity", "value"), attr("treeDensity", "min"), attr("treeDensity", "max")) == ("0.08", "0.01", "0.4")
    assert (attr("undergrowthDensity", "value"), attr("undergrowthDensity", "max")) == ("0.12", "0.5")
    assert (attr("minTreeSpacing", "value"), attr("minTreeSpacing", "max")) == ("2", "6")

    # Camp: 1 fire, 6 tents, 40 % radius, 5 % perimeter trees.
    assert (attr("nFires", "value"), attr("nFires", "max")) == ("1", "4")
    assert (attr("nTents", "value"), attr("nTents", "min"), attr("nTents", "max")) == ("6", "2", "16")
    assert (attr("campRadius", "value"), attr("campRadius", "min"), attr("campRadius", "max")) == ("0.4", "0.2", "0.7")
    assert (attr("perimeterTreeDensity", "value"), attr("perimeterTreeDensity", "max")) == ("0.05", "0.25")

    # Village: 10 buildings, sizes 2/4, 6 % trees, 20 % branchiness.
    assert (attr("nBuildings", "value"), attr("nBuildings", "min"), attr("nBuildings", "max")) == ("10", "2", "30")
    assert (attr("minBuildingSize", "value"), attr("minBuildingSize", "max")) == ("2", "8")
    assert (attr("maxBuildingSize", "value"), attr("maxBuildingSize", "max")) == ("4", "10")
    assert (attr("vilTreeDensity", "value"), attr("vilTreeDensity", "max")) == ("0.06", "0.25")
    assert attr("roadBranchiness", "value") == "0.2"

    defaults = GenerateRequest()
    assert (
        defaults.n_rows, defaults.n_cols, defaults.min_size, defaults.max_size,
        defaults.max_rooms, defaults.door_probability,
    ) == (20, 20, 2, 4, 10, 1.0)
    assert (defaults.tree_density, defaults.undergrowth_density, defaults.min_tree_spacing) == (0.08, 0.12, 2)
    assert (defaults.n_fires, defaults.n_tents, defaults.camp_radius, defaults.perimeter_tree_density) == (1, 6, 0.4, 0.05)
    assert (
        defaults.n_buildings, defaults.min_building_size, defaults.max_building_size,
        defaults.road_branchiness,
    ) == (10, 2, 4, 0.2)


def test_mobile_view_switch_and_edge_hover_are_wired(client):
    http, _, _ = client
    page = http.get("/").get_data(as_text=True)
    assert 'class="mobile-view-switch"' in page
    assert 'data-view="settings"' in page and 'data-view="map"' in page
    assert 'id="mobileSaveBtn"' in page

    js = http.get("/static/js/main.js").get_data(as_text=True)
    assert "setMobileView(" in js
    assert "updateHoverHighlight(" in js
    assert 'ctx.strokeStyle = "#a6e3a1"' in js
    assert 'document.addEventListener("keyup"' in js

    css = http.get("/static/css/style.css").get_data(as_text=True)
    assert "@media (max-width: 768px)" in css
    assert "@media (max-width: 480px)" in css
    assert "body.mobile-view-map .control-panel" in css
    assert "body:not(.mobile-view-map) .canvas-area" in css


def test_ui_assets_are_self_hosted(client):
    """No runtime CDN: the page and its fonts must come from Flask."""
    http, _, _ = client
    page = http.get("/").get_data(as_text=True)
    assert "https://" not in page and "http://" not in page

    fonts_css = http.get("/static/css/fonts.css").get_data(as_text=True)
    assert 'font-family: "Noto Sans"' in fonts_css
    assert 'font-family: "Noto Color Emoji"' in fonts_css
    assert "https://" not in fonts_css and "http://" not in fonts_css
    assert fonts_css.count("@font-face") == 7

    font_paths = [
        *(f"/static/fonts/noto-sans-{subset}-{weight}.woff2"
          for subset in ("cyrillic", "latin") for weight in (400, 600, 700)),
        "/static/fonts/noto-color-emoji-400.woff2",
        "/static/fonts/LICENSE-Noto-Sans.txt",
        "/static/fonts/LICENSE-Noto-Color-Emoji.txt",
    ]
    for path in font_paths:
        response = http.get(path)
        assert response.status_code == 200, path
        assert len(response.data) > 0, path
