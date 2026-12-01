"""Draws the NIHON app icons (Taro on a red tile) into frontend/public. Run: python tools/make_icons.py"""
from pathlib import Path
from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parents[1] / "frontend" / "public"
RED, DARK, WHITE, INK, PINK = (188, 0, 45), (142, 0, 34), (255, 255, 255), (31, 31, 46), (255, 179, 193)


def taro(size: int, safe: float, bg=RED) -> Image.Image:
    """Mascot on a red tile; `safe` is the fraction of the tile the mascot may use (maskable icons need ~0.62)."""
    S = 1024
    im = Image.new("RGBA", (S, S), bg if bg is not None else (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    u = S * safe / 120  # mascot is designed on a 120-unit grid
    ox = oy = S * (1 - safe) / 2

    def p(x, y):
        return (ox + x * u, oy + y * u)

    def circle(cx, cy, r, fill, outline=None, w=0):
        d.ellipse([p(cx - r, cy - r), p(cx + r, cy + r)], fill=fill, outline=outline, width=int(w * u))

    d.polygon([p(22, 40), p(26, 8), p(54, 28)], fill=WHITE)      # ears
    d.polygon([p(98, 40), p(94, 8), p(66, 28)], fill=WHITE)
    d.polygon([p(29, 30), p(30, 17), p(42, 27)], fill=RED)
    d.polygon([p(91, 30), p(90, 17), p(78, 27)], fill=RED)
    d.ellipse([p(14, 30), p(106, 114)], fill=WHITE, outline=DARK, width=int(3 * u))  # body
    circle(42, 58, 5, INK); circle(78, 58, 5, INK)                # eyes
    d.arc([p(52, 66), p(68, 82)], 20, 160, fill=INK, width=int(3.5 * u))  # smile
    circle(30, 70, 6, PINK); circle(90, 70, 6, PINK)              # cheeks
    circle(60, 100, 11, RED)                                      # hinomaru
    return im.resize((size, size), Image.LANCZOS)


def android(res_dir: Path) -> None:
    """Launcher icons for the Android app: legacy square + round, and the adaptive-icon foreground."""
    dens = {"mdpi": 1, "hdpi": 1.5, "xhdpi": 2, "xxhdpi": 3, "xxxhdpi": 4}
    for name, f in dens.items():
        d = res_dir / f"mipmap-{name}"
        d.mkdir(parents=True, exist_ok=True)
        sq = int(48 * f)
        taro(sq, 0.86).convert("RGBA").save(d / "ic_launcher.png")
        round_ = taro(sq, 0.86).convert("RGBA")
        mask = Image.new("L", (sq * 4, sq * 4), 0)
        ImageDraw.Draw(mask).ellipse([0, 0, sq * 4 - 1, sq * 4 - 1], fill=255)
        round_.putalpha(mask.resize((sq, sq), Image.LANCZOS))
        round_.save(d / "ic_launcher_round.png")
        fg = int(108 * f)  # adaptive icons are 108dp; the visible part is the middle 72dp
        taro(fg, 0.58, bg=None).save(d / "ic_launcher_foreground.png")
    (res_dir / "values").mkdir(parents=True, exist_ok=True)
    (res_dir / "values" / "ic_launcher_background.xml").write_text(
        '<?xml version="1.0" encoding="utf-8"?>
<resources>
    <color name="ic_launcher_background">#BC002D</color>
</resources>
')


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    taro(192, 0.86).convert("RGB").save(OUT / "icon-192.png")
    taro(512, 0.86).convert("RGB").save(OUT / "icon-512.png")
    taro(512, 0.62).convert("RGB").save(OUT / "icon-maskable-512.png")   # Android crops these into circles, so keep the mascot inside
    taro(180, 0.86).convert("RGB").save(OUT / "apple-touch-icon.png")
    taro(48, 0.9).convert("RGB").save(OUT / "favicon.png")
    print("web icons written to", OUT)
    res = Path(__file__).resolve().parents[1] / "frontend" / "android" / "app" / "src" / "main" / "res"
    if res.exists():
        android(res)
        print("android icons written to", res)
