# AGENTS.md — Development Guide for DonJuan

## Project Overview

DonJuan is a Python package for procedurally generating tabletop battle-map
scenes. It started as a modular rebuild of the
[donjon dungeon generator](https://donjon.bin.sh/fantasy/dungeon/), and now
supports multiple scene types with dedicated renderers, FoundryVTT export, a
PyQt5 desktop GUI, and a Flask browser UI.

Current version: **0.0.3** (active development). This repository is the Flask
fork (`https://github.com/dimasbotyara/donjuan-flask`); the generation library
and desktop GUI come from upstream
(`https://github.com/tmcclintock/donjuan.git`).

Implemented scene types:
- `dungeon`
- `forest`
- `camp`
- `village`

---

## Architecture

### Package layout

```text
donjuan/
├── core/      # shared cells, edges, grids, spaces, exporters, reusable Room/Hallway
├── dungeon/   # dungeon-specific generation, rendering, export
├── forest/    # forest-specific generation, rendering, export
├── camp/      # camp-specific generation, rendering, export
└── village/   # village-specific generation, rendering, export

app.py         # Flask application factory / entry point
api/           # JSON blueprint (generate, edit, export, overlay, download)
services/      # generation service layer and session store
templates/     # Jinja templates (index.html, base.html)
static/        # CSS, JS, self-hosted fonts, generated maps under static/temp/
gui/           # PyQt5 desktop GUI
run_gui.py     # desktop GUI entry point
tests/         # pytest suite (library, API, Flask parity, GUI)
```

### Shared core model

```text
Scene
├── Grid (SquareGrid | HexGrid)
│   ├── cells: List[List[Cell]]
│   └── edges: List[List[List[Edge]]]
└── scene_type: str

Space (abstract)
├── Room      — reusable enterable interior/building space
└── Hallway   — reusable ordered path/road/corridor space

Cell (abstract)
├── SquareCell  (_n_sides = 4)
└── HexCell     (_n_sides = 6)

Edge
├── cell1, cell2: Optional[Cell]
└── has_door: bool

DoorSpace
├── Archway
├── Door
└── Portcullis
```

Scene-specific containers:

- `Dungeon` keeps `rooms`, `hallways`, and `room_entrances`
- `ForestScene` keeps `trees` and `undergrowth`
- `CampScene` keeps `fires`, `tents`, `paths`, and `trees`
- `VillageScene` keeps `buildings`, `roads`, `trees`, and `building_entrances`

### Coordinate system

All coordinates are `(y, x)` — row first, column second. `cell.y` is the row
index (0 = top), `cell.x` is the column index.

### Cell states

- `cell.filled = True` — solid blocker / wall / tree obstacle
- `cell.filled = False` — open traversable space
- `cell.space` — the `Space` this cell belongs to (`None` for plain terrain)

### Edge / door logic

`edge.has_door = True` is the single source of truth for whether an edge is a
passage/door. Renderers and FoundryVTT exporters read this flag directly.

Key invariants:
- Doors are only valid between two unfilled cells.
- `HallwayRandomizer._clear_interior_doors()` removes `has_door=True` flags
  that become interior to open space.
- When dungeon edit mode paints a cell, all `has_door` flags on its edges are
  cleared to avoid stale markings.

### Randomizer architecture

All randomizers extend `Randomizer` and may override:
- `randomize_cell(cell)`
- `randomize_dungeon(dungeon)`
- `randomize_grid(grid)`
- `randomize_hallway(hallway)`
- `randomize_room_entrances(room, *args)`
- `randomize_room_size(room, *args)`
- `randomize_room_name(room, *args)`
- `randomize_room_position(room, *args)`

Reusable randomizers in `core`:
- `RoomSizeRandomizer`
- `RoomPositionRandomizer`

Dungeon-specific randomizers in `dungeon`:
- `AlphaNumRoomName`
- `RoomEntrancesRandomizer`
- `HallwayRandomizer`
- `DungeonRandomizer`

Village generation uses shared `Room` / `Hallway` primitives plus a dedicated
`VillageRandomizer`.

---

## Renderers

| Class | Scene / grid | Output |
|---|---|---|
| `Renderer` | generic square-grid dungeon | `ax.imshow` of filled-grid boolean array |
| `HexRenderer` | dungeon hex grid | matplotlib hex polygons |
| `TexturedRenderer` | dungeon square grid | PIL-based dungeon texture pipeline |
| `ForestRenderer` | forest | textured outdoor forest image |
| `CampRenderer` | camp | textured camp image |
| `VillageRenderer` | village | textured village image |

All accept `render(scene, save=False)` and return `(fig, ax)`. PIL-backed
renderers store `_last_image` for full-resolution saves.

### Dungeon texture packs and themes

Dungeon packs are defined in `donjuan/dungeon/renderer.py`.
Available packs:
- `stone`
- `cave`
- `wood`
- `sandstone`

`SPACE_THEMES` maps theme keys to dungeon floor-colour overrides.

To add a new dungeon theme:
1. append to `SPACE_THEMES` in `donjuan/dungeon/renderer.py`
2. add a matching swatch to `_THEME_SWATCHES` in `gui/widgets.py`

---

## FoundryVTT export

Shared export base:
- `donjuan/core/exporter.py` → `FoundryExporter`

Scene-specific exporters:
- `DungeonExporter`
- `ForestExporter`
- `CampExporter`
- `VillageExporter`

Current export semantics:
- Dungeon: solid walls, doors, torch lights
- Forest: circular tree blockers, movement-only undergrowth walls
- Camp: circular tree blockers, movement-only tent walls, fire lights
- Village: building perimeter walls/doors, circular tree blockers, open roads

---

## Key Gotchas

- **`Hallway.append_ordered_cell_list` is broken** — it appends to a throw-away
  `list(self._ordered_cells)` copy. Always build the cell list externally and
  pass it to `Hallway(ordered_cells=..., name=...)`.
- **`scene.emplace_space(space)`** re-links all edges via
  `grid.link_edges_to_cells()`. Call it after adding cells to a space.
- **Room/building names must be unique** — scene containers use `name` as the
  dict key.
- **`_build_spanning_tree` uses `id(room)`** instead of `room.name` to avoid
  collisions when names repeat.
- **`DungeonCanvas.update_figure()` destroys the canvas** — old matplotlib
  connection IDs become invalid after a rerender.
- **Slow tests** — rendering tests that write PNG files are marked
  `@pytest.mark.slow` and skipped by default. Run them with `pytest --runslow`.

---

## Running Tests

```bash
# Fast tests only (default)
python3 -m pytest tests/ -m "not slow"

# Include slow rendering tests
python3 -m pytest tests/ --runslow

# Single file
python3 -m pytest tests/village_test.py -v
```

GitHub Actions (`.github/workflows/tests.yml`) runs the full suite on Python
3.10–3.12 for every push and pull request. The **Tests** badge in `README.md`
points at that workflow on `main`.

The Flask UI has its own parity/regression tests in
`tests/flask_parity_test.py`. The three GUI test modules import PyQt5 at module
level, so they self-skip when PyQt5 or the system OpenGL libraries are
unavailable (e.g. a headless web-only server). To exercise them anyway on a
headless box, run Qt offscreen:

```bash
QT_QPA_PLATFORM=offscreen python3 -m pytest tests/ --runslow
```

---

## Code Style

Upstream uses pre-commit hooks for **isort** (import ordering), **black**
(formatting, Python 3.7 target), and **flake8** (linting). Those config files
are intentionally not part of this Flask fork, but new code should follow the
same conventions. All public methods and classes use type annotations.
Docstrings follow Google style.

---

## GUI (`gui/` package)

Run with `python run_gui.py` from the repo root (requires `PyQt5`,
`matplotlib`, `Pillow`, `numpy`).

### Files

| File | Role |
|---|---|
| `gui/app.py` | `DonJuanApp(QMainWindow)` — widget tree, menu bar, entry point |
| `gui/controller.py` | `AppController` — generation, export, save, undo, overlay |
| `gui/widgets.py` | `ControlPanel`, `DungeonCanvas`, shared GUI widgets |
| `gui/edit_controller.py` | dungeon-only edit mode |
| `run_gui.py` | top-level entry point |

### Current GUI behavior

- Scene selector includes `Dungeon`, `Forest`, `Camp`, and `Village`
- Foundry export is available for all four scene types
- Foundry hover preview draws exported walls/doors/lights on top of the render
- Edit mode is currently dungeon-only

### Edit mode

`EditController` is recreated after each dungeon generation. It supports:

| Interaction | Action |
|---|---|
| Click / drag | Paint cells filled ↔ open |
| Shift (hold) | Highlight the nearest edge in green |
| Shift + click | Toggle `edge.has_door` |
| Alt + click | Apply the selected dungeon theme |
| Cmd + Z | Undo (max 20 snapshots) |

The undo snapshot captures `(filled, space)` per cell and `has_door` per edge.

---

## Web UI (`api/`, `services/`, `templates/`, `static/`)

Run with `python app.py` from the repo root, then open
<http://localhost:5000>. The server binds to `0.0.0.0` so it also works over a
LAN. Dependencies are Flask, pydantic, numpy, Pillow and matplotlib (see
`requirements.txt`; optional extras live in `requirements-pyqt.txt` and `requirements-test.txt`).

### Files

| File | Role |
|---|---|
| `app.py` | Flask app, blueprint registration, index route |
| `api/routes.py` | JSON endpoints and request validation |
| `api/schemas.py` | pydantic request/response models (defaults mirror the GUI) |
| `services/generator.py` | scene generation, rendering, sessions, edit mutations |
| `templates/index.html` | controls, canvas, edit tools, export modal |
| `static/js/main.js` | API calls, edit overlay, undo, mobile panel switch |
| `static/css/style.css` | Catppuccin theme, responsive layout |
| `static/css/fonts.css` | `@font-face` declarations for the bundled fonts |
| `static/fonts/` | Noto Sans (Cyrillic/Latin) + Noto Color Emoji subset, OFL 1.1 |

### No CDN

Everything the page needs is served by Flask. Do not introduce `<script>` or
`<link>` tags pointing at CDNs, Google Fonts, etc. UI text uses the locally
bundled **Noto Sans**; emoji use a **Noto Color Emoji** subset. Both are
declared in `static/css/fonts.css`; see `static/fonts/README.md` for the
subset command and licenses. Buttons and form controls inherit the body font
(`button, input, select, textarea { font-family: inherit; }`), otherwise the
UA default (Arial) would bypass the bundled emoji font.

### Defaults and parity

The web controls use the **same defaults and ranges as `gui/widgets.py`**:
20×20 square grid, textured "stone" dungeon, min/max room 2/4, 10 rooms,
100 % doors; forest 8 % trees, 12 % undergrowth, spacing 2; camp 1 fire,
6 tents, 40 % radius, 5 % perimeter trees; village 10 buildings, sizes 2–4,
6 % trees, 20 % branchiness. Keep `templates/index.html` and
`api/schemas.py` in sync with the GUI if a default changes.

### Web edit mode

Available for square dungeons (textured or grid) and villages, matching the
GUI where possible:

| Interaction | Action |
|---|---|
| Click / drag | Paint cells; for villages use the selected tool |
| Shift (hold) | Highlight the nearest dungeon edge in green |
| Shift + click / right-click | Cycle a dungeon door |
| Alt + click | Apply a room/hallway theme |
| Village tool | Building, road, tree, eraser or door |
| Ctrl + Z / Undo button | Undo one stroke (max 20 snapshots) |

A server-side snapshot is taken once per drag stroke / door / theme action.
Hex dungeons stay view-only because the overlay math is square-grid based.

### Mobile layout

At ≤768 px the two columns become a single panel with a **Настройки / Карта**
switch; generating a map automatically opens the map panel. The 💾 button in
that switch downloads the current PNG. At ≤480 px the header subtitle and
footer shrink, modals fit the viewport and toasts span the bottom edge.

### README screenshots

Screenshots under `docs/screenshots/` are produced with Playwright. With a
running server and Playwright's Chromium installed:

```bash
python scripts/capture_screenshots.py --base-url http://127.0.0.1:5000
```

---

## What's Implemented

| Feature | Status |
|---|---|
| Shared core model (`Scene`, `Space`, `Cell`, `Edge`, `Room`, `Hallway`, `DoorSpace`) | Done |
| SquareGrid + HexGrid | Done |
| Dungeon generation/render/export | Done |
| Forest generation/render/export | Done |
| Camp generation/render/export | Done |
| Village generation/render/export | Done |
| Foundry movement-only terrain walls | Done |
| PyQt5 GUI with 4 scene types | Done |
| Dungeon edit mode | Done |
| Flask web UI with 4 scene types | Done |
| Web edit mode (square dungeons + villages) with undo | Done |
| Responsive web layout (settings/map switch, phone breakpoint) | Done |
| Web edge-hover highlight in dungeon edit mode | Done |
| Self-hosted fonts, no runtime CDN | Done |
| GitHub Actions test workflow + README badge | Done |

## What's Not Yet Implemented

| Feature | Notes |
|---|---|
| Hex edit mode | Click→cell math for axial hex coords is non-trivial |
| Loop hallways in dungeons | `HallwayRandomizer` currently produces a strict MST |
| Multi-floor dungeons | No staircase-linked multi-grid model yet |
| Forest/camp edit mode | Only dungeons and villages have dedicated edit interactions |
| Re-run hallways after dungeon editing | Hand-carved open cells without `space` are not rewired as hallways |
