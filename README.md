# 🎲 DonJuan Flask

[![License: CC0 1.0](https://img.shields.io/badge/License-CC0%201.0-lightgrey.svg)](http://creativecommons.org/publicdomain/zero/1.0/)
[![Tests](https://github.com/dimasbotyara/donjuan-flask/actions/workflows/tests.yml/badge.svg?branch=main)](https://github.com/dimasbotyara/donjuan-flask/actions/workflows/tests.yml)

A procedural **battle-map generator** for tabletop RPG scenes, served from your browser. This is a Flask-powered rewrite of [`donjuan`](https://github.com/tmcclintock/donjuan), which itself began as a rebuild of the original [donjon dungeon generator](https://donjon.bin.sh/fantasy/dungeon/).

## 📑 Contents

- [✨ Features](#-features)
- [🖼️ Screenshots](#-screenshots)
- [🚀 Quick start](#-quick-start)
- [🔌 API](#-api)
- [📦 Package layout](#-package-layout)
- [🧪 Testing](#-testing)
- [📄 License & credits](#-license--credits)

## ✨ Features

- **Four scene types** — 🏰 **Dungeon**, 🌲 **Forest**, 🏕️ **Camp**, 🏘️ **Village**, each with its own generator, renderer and export
- **Generate panel** — room/building sizing, road & corridor parameters, tree/undergrowth density, camp layout, texture packs and seed replay
- **Texture packs** — dungeon rendering ships with four built-in packs (Stone, Cave, Wood, Sandstone) and toggleable wall shadows, torchlight, moss & cracks, pillars and wall outlines
- **Edit mode** (square dungeons and villages) — drag to paint cells; hold **Shift** to highlight the edge under the cursor; cycle door types; apply room themes; paint village buildings, roads and trees or erase them; undo up to 20 complete strokes
- **Room themes** — six floor-colour presets (Default, Treasury, Throne, Prison, Barracks, Crypt)
- **FoundryVTT export** — every scene type exports as a bundle (background image + JSON) ready to import into [Foundry Virtual Tabletop](https://foundryvtt.com/)
- **Desktop-GUI parity** — the web controls start with exactly the same values and ranges as the PyQt5 GUI (20×20 grid, 2–4 room sizes, 8 % forest density, 1 campfire / 6 tents, 10 village buildings, …)
- **Phone-friendly layout** — below 768 px the sidebar and map become a **Настройки / Карта** switch; generating a map opens it automatically and the 💾 button downloads the PNG
- **No CDN at runtime** — CSS, JavaScript, UI fonts (Noto Sans + a Noto Color Emoji subset) and textures are served from `static/`; the page makes no third-party requests and works on an isolated LAN

## 🖼️ Screenshots

![DonJuan web UI showing a generated textured dungeon](docs/screenshots/desktop-dungeon.png)

| 🌲 Forest | ⛺ Camp |
|:---:|:---:|
| ![Forest scene](docs/screenshots/desktop-forest.png) | ![Camp scene](docs/screenshots/desktop-camp.png) |
| 🏘️ Village | ✏️ Edit mode with edge hover |
| ![Village scene](docs/screenshots/desktop-village.png) | ![Edit mode with the nearest edge highlighted](docs/screenshots/desktop-edit-hover.png) |

<p align="center">
  <img src="docs/screenshots/mobile-settings.png" width="300" alt="Mobile settings panel">
  <img src="docs/screenshots/mobile-dungeon.png" width="300" alt="Mobile map panel">
</p>

The screenshots are captured with [Playwright](https://playwright.dev/python/)
using fixed seeds, so they can be reproduced:

```bash
python app.py                           # terminal 1
pip install playwright                  # terminal 2
python -m playwright install chromium
python scripts/capture_screenshots.py
```

## 🚀 Quick start

```bash
git clone https://github.com/dimasbotyara/donjuan-flask
cd donjuan-flask
pip install -r requirements.txt
python app.py
```

Open **http://localhost:5000** and generate. For a square dungeon (textured or simple) or a village, enable Edit mode (`Ctrl+Shift+E`): drag to paint, hold **Shift** to highlight the nearest dungeon edge, Shift-click (or right-click) it to cycle doors, Alt-click to apply a theme; for villages choose a tool first. Ctrl+Z undoes the last stroke. Hex dungeons remain view-only in the browser (as in the desktop GUI). The server binds to `0.0.0.0`, so friends on your LAN can use it too.

> A legacy PyQt5 desktop GUI also lives in `gui/` (upstream heritage). It is optional: install it with `pip install -r requirements-pyqt.txt`, then launch it with `python run_gui.py` (or `python -c "from gui.app import main; main()"`).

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
- `static/fonts/` — self-hosted Noto Sans and Noto Color Emoji subset (SIL OFL 1.1)
- `scripts/` — dev utilities (Playwright screenshot capture)
- `gui/` — legacy PyQt5 desktop GUI

## 🧪 Testing

Install the test dependencies (pytest, coverage; includes the core requirements) with `pip install -r requirements-test.txt`. Add `-r requirements-pyqt.txt` to also run the GUI tests. Fast suite:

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

[GitHub Actions](.github/workflows/tests.yml) runs the full suite on Python
3.10, 3.11 and 3.12 for every push and pull request; the **Tests** badge at the
top of this README reflects the latest `main` run.

## 📄 License & credits

Released under [CC0 1.0](http://creativecommons.org/publicdomain/zero/1.0/) (inherited from upstream).

- Upstream project: [tmcclintock/donjuan](https://github.com/tmcclintock/donjuan) · [docs](https://donjuan.readthedocs.io/en/latest/)
- Original inspiration: [donjon dungeon generator](https://donjon.bin.sh/fantasy/dungeon/)
- Fonts: [Noto Sans](https://github.com/notofonts/latin-greek-cyrillic) and [Noto Color Emoji](https://github.com/googlefonts/noto-emoji) (SIL OFL 1.1); license texts live in `static/fonts/`.
