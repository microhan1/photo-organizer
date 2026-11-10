"""Draw assets/splash.png, the picture the exe shows while it unpacks (PyInstaller --splash).

    python assets/make_splash.py

The icon from make_icon.py, the name "Photo Organizer" and, in small type, the name in the
other three languages. Drawn at 4x and scaled down for smooth edges; kept small (a few KB).
"""
from __future__ import annotations

import os

from PIL import Image, ImageDraw, ImageFont

import make_icon

HERE = os.path.dirname(os.path.abspath(__file__))
K = 4  # supersampling
W, H = 320, 112
INK, MUTED, RULE = (31, 35, 40), (107, 114, 128), (224, 224, 224)  # theme text, muted, border
FONTS = r"C:\Windows\Fonts"


def font(names: tuple[str, ...], size: int) -> ImageFont.FreeTypeFont:
    for name in names:
        path = os.path.join(FONTS, name)
        if os.path.isfile(path):
            return ImageFont.truetype(path, size * K)
    return ImageFont.load_default(size * K)


def draw() -> Image.Image:
    im = Image.new("RGB", (W * K, H * K), "white")
    d = ImageDraw.Draw(im)
    d.rectangle((0, 0, W * K - 1, H * K - 1), outline=RULE, width=K)
    icon = make_icon.draw(64 * K)
    im.paste(icon, (24 * K, 24 * K), icon)
    title = font(("segoeuib.ttf", "seguisb.ttf", "arialbd.ttf"), 26)
    d.text((104 * K, 46 * K), "Photo Organizer", font=title, fill=INK, anchor="lm")
    # PIL has no font fallback: each name is drawn with its own language's font (Malgun Gothic
    # has no "写", Yu Gothic no Hangul), the separators with the Korean one.
    small = {lang: font(names, 11) for lang, names in
             (("ko", ("malgun.ttf",)), ("zh", ("msyh.ttc",)), ("ja", ("YuGothM.ttc", "meiryo.ttc")))}
    x = 105 * K
    for lang, text in (("ko", "사진 정리"), ("ko", "  ·  "), ("zh", "照片整理"), ("ko", "  ·  "), ("ja", "写真整理")):
        d.text((x, 74 * K), text, font=small[lang], fill=MUTED, anchor="lm")
        x += d.textlength(text, font=small[lang])
    return im.resize((W, H), Image.Resampling.LANCZOS)


def main() -> None:
    out = os.path.join(HERE, "splash.png")
    draw().convert("P", palette=Image.Palette.ADAPTIVE, colors=64).save(out, optimize=True)
    print(out, os.path.getsize(out), "bytes")


if __name__ == "__main__":
    main()
