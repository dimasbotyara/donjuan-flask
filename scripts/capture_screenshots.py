#!/usr/bin/env python3
"""Capture the README screenshots with Playwright.

Start the Flask app first (``python app.py``), then run:

    python scripts/capture_screenshots.py

The script uses Playwright's bundled Chromium by default. Point it at another
build with ``--executable /path/to/chrome`` or the
``PLAYWRIGHT_CHROMIUM_EXECUTABLE`` environment variable.

The generated PNGs are written to ``docs/screenshots/`` and are referenced from
``README.md``. Seeds are fixed so that repeated runs produce the same maps.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

REPO_ROOT = Path(__file__).resolve().parent.parent
DEFAULT_OUT_DIR = REPO_ROOT / "docs" / "screenshots"
DEFAULT_BASE_URL = "http://127.0.0.1:5000"

# Seeds only affect generation; the grid is 20×20 for every scene so the maps
# match the desktop GUI defaults.
SCENES = {
    "Dungeon": {"seed": 12345, "filename": "desktop-dungeon.png"},
    "Village": {"seed": 2024, "filename": "desktop-village.png"},
    "Forest": {"seed": 4242, "filename": "desktop-forest.png"},
    "Camp": {"seed": 777, "filename": "desktop-camp.png"},
}


def _wait_for_fonts(page: Page) -> None:
    """Block until the locally bundled WOFF2 fonts are ready."""
    page.evaluate("async () => { await document.fonts.ready; }")


def _wait_for_map(page: Page) -> None:
    """Wait until the generated map is displayed and fully decoded."""
    page.wait_for_selector("#canvasWrapper:not(.hidden)", timeout=60_000)
    page.wait_for_function(
        """() => {
            const img = document.querySelector('#mapImage');
            return img && img.complete && img.naturalWidth > 0;
        }""",
        timeout=30_000,
    )
    page.wait_for_timeout(250)


def _hide_toasts(page: Page) -> None:
    """Toasts are transient; keep them out of documentation screenshots."""
    page.evaluate(
        """() => document.querySelectorAll('.toast-container').forEach((el) => el.remove())"""
    )


def _select_scene(page: Page, scene: str) -> None:
    page.click(f'.scene-btn[data-type="{scene}"]')
    page.wait_for_timeout(100)


def _generate(page: Page, scene: str, seed: int) -> None:
    _select_scene(page, scene)
    page.fill("#seed", str(seed))
    page.click("#generateBtn")
    _wait_for_map(page)
    page.wait_for_timeout(500)
    _hide_toasts(page)


def _reset_panel_scroll(page: Page) -> None:
    page.evaluate("document.querySelector('#controlPanel').scrollTop = 0")


def capture_desktop_scenes(page: Page, base_url: str, out_dir: Path) -> None:
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(base_url, wait_until="networkidle")
    _wait_for_fonts(page)

    for scene, options in SCENES.items():
        print(f"  desktop {scene.lower()} …", flush=True)
        _generate(page, scene, options["seed"])
        _reset_panel_scroll(page)
        page.mouse.move(10, 10)
        page.wait_for_timeout(150)
        page.screenshot(path=str(out_dir / options["filename"]))


def capture_desktop_edit(page: Page, base_url: str, out_dir: Path) -> None:
    print("  desktop edit-mode hover …", flush=True)
    page.set_viewport_size({"width": 1440, "height": 900})
    page.goto(base_url, wait_until="networkidle")
    _wait_for_fonts(page)
    _generate(page, "Dungeon", SCENES["Dungeon"]["seed"])

    page.evaluate("document.querySelector('#editModeBtn').click()")
    page.wait_for_function(
        "() => document.querySelector('#editOverlay') && !document.querySelector('#editOverlay').classList.contains('hidden')"
    )
    page.evaluate("document.querySelector('#controlPanel').scrollTop = 99999")
    page.wait_for_timeout(200)

    box = page.evaluate(
        """() => {
            const r = document.querySelector('#mapImage').getBoundingClientRect();
            return {x: r.x, y: r.y, width: r.width, height: r.height};
        }"""
    )
    # Hover the edge of an actual door so the green highlight is meaningful.
    overlay = page.evaluate(
        """async () => {
            const src = document.querySelector('#mapImage').src;
            const id = src.split('/').pop().split('.')[0];
            return await (await fetch('/api/overlay/' + id)).json();
        }"""
    )
    tile = overlay.get("tile_size", 48)
    target = None
    for wall in overlay.get("walls", []):
        if not wall.get("door"):
            continue
        x1, y1, x2, y2 = wall["c"]
        if y1 == y2:              # horizontal wall → cell above, bottom edge
            target = (y1 // tile - 1, x1 // tile, 0.5, 0.94)
        else:                     # vertical wall → cell to the left, right edge
            target = (y1 // tile, x1 // tile - 1, 0.94, 0.5)
        break
    row, col, fx, fy = target or (10, 10, 0.5, 0.06)

    x = box["x"] + (col + fx) / 20 * box["width"]
    y = box["y"] + (row + fy) / 20 * box["height"]
    page.keyboard.down("Shift")
    page.mouse.move(x, y, steps=6)
    page.wait_for_timeout(250)
    page.screenshot(path=str(out_dir / "desktop-edit-hover.png"))
    page.keyboard.up("Shift")


def capture_mobile(page: Page, base_url: str, out_dir: Path) -> None:
    print("  mobile settings + map …", flush=True)
    page.set_viewport_size({"width": 390, "height": 844})
    page.goto(base_url, wait_until="networkidle")
    _wait_for_fonts(page)
    page.evaluate("document.querySelector('#controlPanel').scrollTop = 0")
    page.wait_for_timeout(200)
    page.screenshot(path=str(out_dir / "mobile-settings.png"))

    _generate(page, "Dungeon", SCENES["Dungeon"]["seed"])
    page.wait_for_function("() => document.body.classList.contains('mobile-view-map')")
    _hide_toasts(page)
    page.wait_for_timeout(250)
    page.screenshot(path=str(out_dir / "mobile-dungeon.png"))


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--base-url", default=os.environ.get("DONJUAN_BASE_URL", DEFAULT_BASE_URL))
    parser.add_argument("--out-dir", type=Path, default=DEFAULT_OUT_DIR)
    parser.add_argument(
        "--executable",
        default=os.environ.get("PLAYWRIGHT_CHROMIUM_EXECUTABLE"),
        help="Path to a Chromium/Chrome binary (default: Playwright's bundled build)",
    )
    args = parser.parse_args()

    base_url = args.base_url.rstrip("/")
    out_dir: Path = args.out_dir
    out_dir.mkdir(parents=True, exist_ok=True)

    if not base_url.startswith(("http://", "https://")):
        parser.error("--base-url must start with http:// or https://")

    launch_args = ["--no-sandbox", "--disable-dev-shm-usage", "--disable-gpu"]
    launch_kwargs = {"headless": True, "args": launch_args}
    if args.executable:
        launch_kwargs["executable_path"] = args.executable

    with sync_playwright() as playwright:
        browser = playwright.chromium.launch(**launch_kwargs)

        desktop = browser.new_page(viewport={"width": 1440, "height": 900})
        capture_desktop_scenes(desktop, base_url, out_dir)
        capture_desktop_edit(desktop, base_url, out_dir)
        desktop.close()

        mobile = browser.new_page(
            viewport={"width": 390, "height": 844},
            device_scale_factor=2,
            is_mobile=True,
            has_touch=True,
        )
        capture_mobile(mobile, base_url, out_dir)
        mobile.close()

        browser.close()

    print(f"Wrote screenshots to {out_dir}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
