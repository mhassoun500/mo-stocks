#!/usr/bin/env python3
"""The logo in one place: M drawn as price bars that fall and rise, over a green ring.

    python tools/make_logo.py     # assets/logo.svg, app/web/logo.inc, assets/icon.png, assets/icon.ico

Sizes up to 32 px have their own drawing on the pixel grid, so the bars stay apart.
The pictures are made with Chrome through Playwright (CHROME_PATH), only when the logo changes."""
import io
import os

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
INK, ACC = "#f5f8fa", "#45d6a6"
DEFS = ('<defs><linearGradient id="mobg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#143651"/>'
        '<stop offset="1" stop-color="#0a1a2b"/></linearGradient></defs><rect width="128" height="128" rx="28" fill="url(#mobg)"/>')
BARS = [(20, 33, 103), (36, 41, 72), (52, 55, 86), (68, 45, 76), (84, 33, 62), (100, 21, 50)]   # centre, top, bottom
BAR_W, RING = 11.5, (94, 86.5, 11, 11)                                                            # x, y, radius, stroke
# size: bar width, bars (left, top, bottom), ring - all in pixels
SMALL = {16: (2, [(1, 4, 14), (4, 5, 9), (7, 7, 11), (10, 4, 8), (13, 2, 6)], (12.3, 11.7, 1.8, 1.7)),
         24: (3, [(3, 6, 20), (7, 8, 14), (11, 10, 16), (15, 7, 13), (19, 4, 10)], (17.5, 17.5, 2.6, 2.2)),
         32: (3, [(4, 8, 26), (8, 10, 18), (12, 13, 21), (16, 11, 19), (20, 8, 15), (24, 5, 12)], (23, 21.5, 3, 2.8))}


def rect(x, y, w, h, extra="", r=None):
    return '<rect%s x="%g" y="%g" width="%g" height="%g" rx="%g" fill="%s"/>' % (extra, x, y, w, h, w / 2 if r is None else r, INK)


def ring(x, y, r, w, extra=""):
    return '<circle%s cx="%g" cy="%g" r="%g" fill="none" stroke="%s" stroke-width="%g"/>' % (extra, x, y, r, ACC, w)


def svg(body, attrs=""):
    return '<svg%s xmlns="http://www.w3.org/2000/svg" viewBox="0 0 128 128"%s>%s</svg>' % (attrs and attrs[0], attrs and attrs[1], DEFS + body)


def full(moving=False):
    b = "".join(rect(x - BAR_W / 2, t, BAR_W, e - t, ' class="lb" style="--i:%d"' % i if moving else "") for i, (x, t, e) in enumerate(BARS))
    return b + ring(*RING, extra=' class="lo"' if moving else "")


def small(n):
    w, bars, o = SMALL[n]
    u = 128 / n
    return "".join(rect(x * u, t * u, w * u, (e - t) * u, r=w * u * .38) for x, t, e in bars) + ring(*(v * u for v in o))


def write(path, text):
    with open(os.path.join(ROOT, path), "w", encoding="utf-8") as f:
        f.write(text + "\n")


def main():
    from PIL import Image
    from playwright.sync_api import sync_playwright
    write("assets/logo.svg", svg(full()))
    write("app/web/logo.inc", svg(full(True), (' class="logo"', ' role="img" aria-label="شعار Mo Stocks"')))
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=os.environ.get("CHROME_PATH"), args=["--no-sandbox"])

        def shot(n, body):
            pg = b.new_page(viewport={"width": n, "height": n})
            pg.set_content('<body style="margin:0">' + svg(body).replace("<svg ", '<svg style="display:block" width="%d" height="%d" ' % (n, n)))
            im = Image.open(io.BytesIO(pg.screenshot(omit_background=True))).convert("RGBA")
            pg.close()
            return im
        shot(1024, full()).save(os.path.join(ROOT, "assets", "icon.png"))
        pics = [shot(n, small(n) if n in SMALL else full()) for n in (256, 16, 24, 32, 48, 64, 128)]
        b.close()
    pics[0].save(os.path.join(ROOT, "assets", "icon.ico"), sizes=[i.size for i in pics], append_images=pics[1:])


if __name__ == "__main__":
    main()
