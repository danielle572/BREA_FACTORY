"""Screenshots of every room in DEMO mode, CPU only (headless Chromium, --disable-gpu). One browser, closed at the end.

    .venv\\Scripts\\python.exe tools\\screens.py                      every room, desktop 1440 + phone 412 -> screens/
    .venv\\Scripts\\python.exe tools\\screens.py --rooms bench,floor   only these
    .venv\\Scripts\\python.exe tools\\screens.py --out <folder> --still

It serves nothing: the page is opened as a file (DEMO needs no server)."""
import argparse
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(HERE / ".venv" / "pw-browsers"))
from playwright.sync_api import sync_playwright  # noqa: E402

SIZES = {"desktop": (1440, 900, 1, False), "phone": (412, 915, 2, True)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--rooms", default="")
    ap.add_argument("--sizes", default="desktop,phone")
    ap.add_argument("--out", default=str(HERE / "screens"))
    ap.add_argument("--still", action="store_true", help="reduced motion")
    ap.add_argument("--off", action="store_true", help="turn every DEMO switch off first (the 'Switch off' look)")
    ap.add_argument("--js", default="", help="run this in the page after each room opens")
    ap.add_argument("--tag", default="")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    errors = []
    with sync_playwright() as p:
        b = p.chromium.launch(headless=True, args=["--disable-gpu", "--mute-audio"])
        try:
            for name in a.sizes.split(","):
                w, h, scale, touch = SIZES[name]
                ctx = b.new_context(viewport={"width": w, "height": h}, device_scale_factor=scale, has_touch=touch,
                                    is_mobile=touch, reduced_motion="reduce" if a.still else "no-preference")
                page = ctx.new_page()
                page.on("pageerror", lambda e, n=name: errors.append(f"{n}: {e}"))
                page.on("console", lambda m, n=name: errors.append(f"{n}: {m.text}") if m.type == "error" else None)
                page.goto((HERE / "static" / "index.html").as_uri())
                page.wait_for_timeout(600)
                if a.off:
                    page.evaluate("Object.keys(window.DEMO_API('GET','/api/state').switches).forEach(k=>window.DEMO_API('POST','/api/switches/'+k,{on:false}))")
                rooms = [r for r in a.rooms.split(",") if r] or page.evaluate("window.__switchboard.rooms.map(r=>r.k)")
                for k in rooms:
                    page.evaluate("k=>window.__switchboard.go(k)", k)
                    page.wait_for_timeout(1700)
                    if a.js:
                        page.evaluate(a.js)
                        page.wait_for_timeout(700)
                    page.screenshot(path=str(out / f"{k}_{name}{a.tag}.jpg"), type="jpeg", quality=84)
                ctx.close()
        finally:
            b.close()
    for e in sorted(set(errors)):
        print("PAGE ERROR", e)
    print("done", "with errors" if errors else "no page errors")
    return 1 if errors else 0


if __name__ == "__main__":
    sys.exit(main())
