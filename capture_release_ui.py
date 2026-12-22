"""Capture the actual web UI using Chromium; no local saved settings or secrets."""
import argparse
from io import BytesIO
from pathlib import Path
import tempfile
import threading
from unittest.mock import patch
from PIL import Image, ImageDraw
from playwright.sync_api import sync_playwright
import at5_map_builder_ui as ui
from map_providers import test_preset
from release_test import selected_sources

def capture(out, mode, sources):
    out.mkdir(parents=True, exist_ok=False)
    with tempfile.TemporaryDirectory() as temp, patch.object(ui, "STATE_DIR", Path(temp)), patch.object(ui, "STATE_FILE", Path(temp)/"empty.json"):
        ui.state = ui.AppState(test_mode=True)
        server = ui.ThreadingHTTPServer(("127.0.0.1", 0), ui.Handler)
        thread = threading.Thread(target=server.serve_forever, daemon=True)
        thread.start()
        url = f"http://127.0.0.1:{server.server_port}/"
        try:
            with sync_playwright() as p:
                browser = p.chromium.launch()
                context = browser.new_context(viewport={"width": 1920, "height": 1200}, device_scale_factor=1, locale="en-US")
                if mode == "synthetic":
                    image = Image.new("RGB", (256,256), "#e1e9ec")
                    ImageDraw.Draw(image).text((12,120), "SYNTHETIC / NO MAP", fill="#415a66")
                    stream = BytesIO()
                    image.save(stream, format="PNG")
                    def route(r):
                        if r.request.resource_type == "image" and ("unpkg.com" not in r.request.url):
                            r.fulfill(body=stream.getvalue(), content_type="image/png")
                        else:
                            r.continue_()
                    context.route("**/*", route)
                for source in sources:
                    preset = test_preset(source)
                    ui.state.save({**preset, "baseMap": source, "backend": "seabathy",
                                   "seabathyExe": r"C:\SeaBathy\program\sat2at5.exe",
                                   "copyTo": r"C:\AT5-Test", "language": "en", "coordinateFormat": "DMS"})
                    page = context.new_page()
                    try:
                        page.goto(url, wait_until="domcontentloaded", timeout=45000)
                        page.wait_for_function("""s => document.querySelector('#baseMap').value === s &&
                            document.querySelector('#coordinateFormat').value === 'DMS' &&
                            document.querySelector('#command').value.includes('--seabathy-exe') &&
                            document.querySelector('#language').value === 'en' """, arg=source)
                        page.keyboard.press("F8")
                        page.wait_for_function("document.querySelector('#testModeBanner').hidden")
                        page.wait_for_function("""() => typeof previewLayers !== 'undefined' && previewLayers.length &&
                            previewLayers.every(l => !l.isLoading()) &&
                            Array.from(document.querySelectorAll('#map img.leaflet-tile')).some(i => i.complete && i.naturalWidth > 0)""", timeout=45000)
                        # Require a fully loaded base layer, not a screenshot of blank/error tiles.
                        page.wait_for_function("""() => previewLayers[0] && Object.values(previewLayers[0]._tiles || {}).some(t =>
                            t.current && t.el.complete && t.el.naturalWidth > 0) &&
                            Object.values(previewLayers[0]._tiles || {}).filter(t => t.current).every(t =>
                            t.el.complete && t.el.naturalWidth > 0)""", timeout=15000)
                        page.screenshot(path=str(out / f"{source}.png"), animations="disabled")
                    finally:
                        page.close()
                browser.close()
        finally:
            server.shutdown()
            server.server_close()
            thread.join()


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--mode", choices=("synthetic","online"), default="synthetic")
    parser.add_argument("--approved-sources", default="")
    args = parser.parse_args()
    capture(args.out, args.mode, selected_sources(args.mode, args.approved_sources))
