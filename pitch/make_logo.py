#!/usr/bin/env python3
"""Генерирует словесный логотип webscope (текст + акцентная точка).

Брендбук §11: нижний регистр, точка после названия в цвет --accent.
Шрифт — Manrope ExtraBold из pitch/assets/fonts.

Запуск: python3 pitch/make_logo.py
Результат: pitch/assets/pitch5/logo-light.png, logo-dark.png
"""
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

ROOT = Path(__file__).resolve().parent
FONT = ROOT / "assets" / "fonts" / "Manrope-ExtraBold.ttf"
OUT = ROOT / "assets" / "pitch5"

TEXT = "webscope"
DOT = "."
SIZE = 480  # px, потом масштабируется в деке
TRACKING = -0.02  # em, как в брендбуке

INK = "#1c2333"
ACCENT = "#2563eb"
WHITE = "#ffffff"
ACCENT_DARK = "#4f9bff"


def wordmark(path: Path, ink: str, accent: str) -> tuple[int, int]:
    font = ImageFont.truetype(str(FONT), SIZE)
    tracking = TRACKING * SIZE

    width = 0.0
    for ch in TEXT:
        width += font.getlength(ch) + tracking
    width -= tracking
    width += font.getlength(DOT)

    canvas = Image.new("RGBA", (int(width) + SIZE, int(SIZE * 1.6)), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)
    baseline = int(SIZE * 1.15)

    x = SIZE // 2
    for ch in TEXT:
        draw.text((x, baseline), ch, font=font, fill=ink, anchor="ls")
        x += font.getlength(ch) + tracking
    draw.text((x, baseline), DOT, font=font, fill=accent, anchor="ls")

    bbox = canvas.getbbox()
    canvas = canvas.crop(bbox)
    canvas.save(path)
    return canvas.size


if __name__ == "__main__":
    OUT.mkdir(parents=True, exist_ok=True)
    lw, lh = wordmark(OUT / "logo-light.png", INK, ACCENT)
    dw, dh = wordmark(OUT / "logo-dark.png", WHITE, ACCENT_DARK)
    print(f"logo-light.png {lw}x{lh} aspect={lw / lh:.3f}")
    print(f"logo-dark.png  {dw}x{dh} aspect={dw / dh:.3f}")
