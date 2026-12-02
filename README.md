# 🎲 DonJuan Flask

[![License: CC0 1.0](https://img.shields.io/badge/License-CC0%201.0-lightgrey.svg)](http://creativecommons.org/publicdomain/zero/1.0/)

A procedural **battle-map generator** for tabletop RPG scenes, served from your browser. This is a Flask-powered rewrite of [`donjuan`](https://github.com/tmcclintock/donjuan), which itself began as a rebuild of the original [donjon dungeon generator](https://donjon.bin.sh/fantasy/dungeon/).

## 📑 Contents

- [✨ Features](#-features)
- [🚀 Quick start](#-quick-start)
- [🔌 API](#-api)
- [📦 Package layout](#-package-layout)
- [🧪 Testing](#-testing)
- [📄 License & credits](#-license--credits)

## ✨ Features

- **Four scene types** — 🏰 **Dungeon**, 🌲 **Forest**, 🏕️ **Camp**, 🏘️ **Village**, each with its own generator, renderer and export
- **Generate panel** — room/building sizing, road & corridor parameters, tree/undergrowth density, camp layout, texture packs and seed replay
- **Texture packs** — dungeon rendering ships with four built-in packs (Stone, Cave, Wood, Sandstone) and toggleable wall shadows, torchlight, moss & cracks, pillars and wall outlines
- **Edit mode** (square dungeons and villages) — drag to paint cells; cycle door types; apply room themes; paint village buildings, roads and trees or erase them; undo up to 20 complete strokes
- **Room themes** — six floor-colour presets (Default, Treasury, Throne, Prison, Barracks, Crypt)
- **FoundryVTT export** — every scene type exports as a bundle (background image + JSON) ready to import into [Foundry Virtual Tabletop](https://foundryvtt.com/)

## 🚀 Quick start

```bash
git clone https://github.com/dimasbotyara/donjuan-flask
cd donjuan-flask
pip install -r requirements.txt
python app.py
```

Open **http://localhost:5000** and generate. For a square dungeon (textured or simple) or a village, enable Edit mode (`Ctrl+Shift+E`): drag to paint, Shift-click (or right-click) a dungeon edge to cycle doors, Alt-click to apply a theme; for villages choose a tool first. Ctrl+Z undoes the last stroke. Hex dungeons remain view-only in the browser (as in the desktop GUI). The server binds to `0.0.0.0`, so friends on your LAN can use it too.

> A legacy PyQt5 desktop GUI also lives in `gui/` (upstream heritage). PyQt5 is installed with `requirements.txt`; launch it with `python run_gui.py` (or `python -c "from gui.app import main; main()"`).

## 🔌 API

The web UI talks to a JSON API exposed by the `api` blueprint:

| Method | Endpoint | Description |
| --- | --- | --- |
| `POST` | `/api/generate` | Generate a scene |
| `POST` | `/api/export` | Export a scene bundle (FoundryVTT) |
| `GET` | `/api/download/<filename>` | Download generated/exported files |
| `GET` | `/api/overlay/<session_id>` | Walls, doors & lights overlay preview |
| `POST` | `/api/edit/cell` | Paint cells (edit mode) |
| `POST` | `/api/edit/wall` | Legacy wall/door edit |
| `POST` | `/api/edit/action` | Paint stroke, apply theme or cycle door type (records undo) |
| `POST` | `/api/edit/undo` | Undo one complete edit stroke |
| `GET` | `/api/session/<session_id>` | Fetch session state |

## 📦 Package layout

- `donjuan/core` — shared grid/cell/space primitives, Foundry export base classes, reusable `Room` / `Hallway`, room size & position randomizers
- `donjuan/dungeon` · `donjuan/forest` · `donjuan/camp` · `donjuan/village` — scene-specific generation, rendering and export
- `api/` — Flask blueprint with the JSON endpoints
- `services/` — generation service layer
- `templates/`, `static/` — web UI
- `gui/` — legacy PyQt5 desktop GUI

## 🧪 Testing

Requires [pytest](https://docs.pytest.org/en/stable/) (already in `requirements.txt`). Fast suite:

```bash
python3 -m pytest tests/ -m "not slow"
```

Everything, including slow graphical/image-writing tests:

```bash
python3 -m pytest tests/ --runslow
```

The three GUI test modules are skipped automatically when PyQt5 (or its
system OpenGL libraries) cannot be imported — for example on a headless
server that only needs the web app.

## 📄 License & credits

Released under [CC0 1.0](http://creativecommons.org/publicdomain/zero/1.0/) (inherited from upstream).

- Upstream project: [tmcclintock/donjuan](https://github.com/tmcclintock/donjuan) · [docs](https://donjuan.readthedocs.io/en/latest/)
- Original inspiration: [donjon dungeon generator](https://donjon.bin.sh/fantasy/dungeon/)
