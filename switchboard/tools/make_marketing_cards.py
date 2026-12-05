"""Makes the Marketing wing's 4:5 template cards (1080 x 1350 JPEG) in static/marketing/, CPU only (one headless
Chromium with --disable-gpu). Black + the one gold, Cinzel + Tenor Sans, The BOSS logo shrunk only. No AI pictures.

  .venv\\Scripts\\python.exe tools\\make_marketing_cards.py

Placeholder cards say "PLACEHOLDER — real Brea clip coming" and can never be approved."""
import os
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent.parent
STATIC = HERE / "static"
OUT = STATIC / "marketing"
os.environ.setdefault("PLAYWRIGHT_BROWSERS_PATH", str(HERE / ".venv" / "pw-browsers"))

CSS = """
@font-face{font-family:Cinzel;src:url(../fonts/Cinzel.woff2)}@font-face{font-family:Tenor;src:url(../fonts/TenorSans-400.woff2)}
*{margin:0;box-sizing:border-box}html,body{width:1080px;height:1350px;background:#000;overflow:hidden}
.c{position:absolute;inset:0;display:flex;flex-direction:column;align-items:center;justify-content:center;text-align:center;
 background:radial-gradient(120% 80% at 50% 38%,#17130b 0%,#050505 62%,#000 100%);color:#F0DA8D}
.frame{position:absolute;inset:44px;border:2px solid rgba(198,162,88,.75)}
.frame.thick{border:7px solid #C6A258;inset:40px}
.frame.dash{border:4px dashed rgba(198,162,88,.9)}
.logo{width:340px;height:120px;background:url(../brand/the-boss-wordmark.webp) center/contain no-repeat;margin-bottom:70px}
.big{font-family:Cinzel,serif;font-weight:600;font-size:96px;line-height:1.14;letter-spacing:.02em;
 background:linear-gradient(180deg,#FDFCDB,#DFC274 45%,#C6A258);-webkit-background-clip:text;color:transparent}
.mid{font-family:Cinzel,serif;font-size:62px;letter-spacing:.06em;color:#DFC274}
.sm{font-family:Tenor,serif;font-size:40px;letter-spacing:.06em;color:#e9e3d2;margin-top:56px}
.foot{position:absolute;bottom:92px;font-family:Tenor,serif;font-size:30px;letter-spacing:.18em;color:#C6A258}
.n{position:absolute;top:92px;right:100px;font-family:Tenor,serif;font-size:28px;color:#a9a395;letter-spacing:.1em}
.ph{font-family:Cinzel,serif;font-size:84px;letter-spacing:.08em;color:#C6A258}
.ph2{font-family:Tenor,serif;font-size:44px;color:#F0DA8D;margin-top:30px}
.ph3{font-family:Tenor,serif;font-size:34px;color:#a9a395;margin-top:90px;max-width:760px;line-height:1.4}
"""


def card(body, frame=""):
    return f'<div class="c"><div class="frame {frame}"></div>{body}</div>'


def biz(name, n):
    return card(f'<div class="n">{n} / 4</div><div class="logo"></div><div class="big" style="font-size:104px">{name}</div>'
                f'<div class="sm">The BOSS is ready<br>on day one.</div><div class="foot">THEBOSS-APP.COM</div>')


def placeholder(theme):
    return card(f'<div class="ph">PLACEHOLDER</div><div class="ph2">— real Brea clip coming —</div>'
                f'<div class="ph3">{theme}</div><div class="foot">NOT FOR POSTING · CAN\'T BE APPROVED</div>', "dash")


CARDS = {
    "tue_calendar.jpg": card('<div class="logo"></div><div class="big">Your calendar.<br>Your clients.<br>Checkout.</div>'
                             '<div class="sm">One place. Beautifully run.</div><div class="foot">THEBOSS-APP.COM</div>'),
    "tue_calendar_v2.jpg": card('<div class="logo"></div><div class="big">Your calendar.<br>Your clients.<br>Checkout.</div>'
                                '<div class="sm">One place. Beautifully run.</div><div class="foot">THEBOSS-APP.COM</div>',
                                "thick"),
    "thu_lash.jpg": biz("Lash studio", 1),
    "thu_salon.jpg": biz("Salon", 2),
    "thu_spa.jpg": biz("Spa", 3),
    "thu_shop.jpg": biz("Shop", 4),
    "placeholder_wed.jpg": placeholder("Wednesday: Brea books an appointment by text"),
    "placeholder_fri.jpg": placeholder("Friday: your payroll numbers, ready"),
    "placeholder_sun.jpg": placeholder("Sunday: start your free trial, Brea interviews for the job"),
}


def main():
    from playwright.sync_api import sync_playwright
    OUT.mkdir(exist_ok=True)
    tmp = OUT / "_card.html"
    try:
        with sync_playwright() as p:
            b = p.chromium.launch(headless=True, args=["--disable-gpu", "--mute-audio"])
            pg = b.new_page(viewport={"width": 1080, "height": 1350})
            for name, body in CARDS.items():
                tmp.write_text(f"<!doctype html><meta charset=utf-8><style>{CSS}</style>{body}", encoding="utf-8")
                pg.goto(tmp.as_uri())
                pg.evaluate("document.fonts.ready")
                pg.wait_for_timeout(150)
                pg.screenshot(path=str(OUT / name), type="jpeg", quality=90)
                print("made", name)
            b.close()
    finally:
        tmp.unlink(missing_ok=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
