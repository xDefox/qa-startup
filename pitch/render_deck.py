#!/usr/bin/env python3
"""Рендерит питч webscope в PDF, исполняя команды DeckCraft напрямую.

Зачем: `build_deck.py` / `build_pitch5.py` — это генераторы потока команд для
`deckcraft-cli` (внешний AppImage, которого в CI и на чистой машине нет).
Этот файл читает тот же поток `Deck.cmds` и рисует PDF через reportlab,
без CLI. Шрифты и картинки берутся из `pitch/assets/`.

Запуск:
    python3 pitch/render_deck.py                      # v3 → PDF
    python3 pitch/render_deck.py --builder original    # нетронутый build_pitch5.py
    python3 pitch/render_deck.py --out my.pdf
    python3 pitch/render_deck.py --all                # включая скрытые Q&A
    python3 pitch/render_deck.py --notes              # вместе с заметками в stdout

Результат по умолчанию: pitch/webscope-pitch-5min-v3.pdf
(для --builder original: pitch/webscope-pitch-5min-original.pdf)
Поддерживаются команды, которые реально используют build_deck.py/build_pitch5.py:
file.*, design.*, slide.new/hide/notes, insert.textBox, insert.picture,
format.* (font, size, bold, color, align, anchor, lineSpacing, margins,
wrap, spacing, caps), shape.insert/fill/line/adjust/effects.
"""
from __future__ import annotations

import argparse
import json
import sys
from dataclasses import dataclass, field
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets"
LOCAL_FONTS = ROOT / "fonts"      # наши ttf с латиницей + кириллицей
W, H = 960.0, 540.0


# ------------------------------------------------------------------ шрифты
def _register_fonts() -> dict[str, tuple[str, str]]:
    """Регистрирует ttf и возвращает карту family → (regular, bold)."""
    faces: dict[str, str] = {}
    pairs = [
        ("Manrope", ASSETS / "fonts" / "Manrope-Regular.ttf",
         ASSETS / "fonts" / "Manrope-Bold.ttf"),
        ("Mono", LOCAL_FONTS / "JetBrainsMono-400.ttf",
         LOCAL_FONTS / "JetBrainsMono-700.ttf"),
    ]
    fam: dict[str, tuple[str, str]] = {}
    for name, regular, bold in pairs:
        for suffix, path in (("R", regular), ("B", bold)):
            key = f"{name}-{suffix}"
            if path.exists():
                pdfmetrics.registerFont(TTFont(key, str(path)))
                faces[key] = str(path)
        if f"{name}-R" in faces:
            fam[name] = (f"{name}-R", f"{name}-B" if f"{name}-B" in faces else f"{name}-R")
    # алиасы: в деке встречаются разные имена одного и того же
    fam["Noto Sans"] = fam["Manrope"]
    fam["Noto Serif"] = fam["Manrope"]
    dejavu = Path("/usr/share/fonts/truetype/dejavu")
    for suffix, name in (("R", "DejaVuSans.ttf"), ("B", "DejaVuSans-Bold.ttf")):
        path = dejavu / name
        if path.exists():
            pdfmetrics.registerFont(TTFont(f"Fallback-{suffix}", str(path)))
            fam[f"Fallback"] = ("Fallback-R", "Fallback-B")
    fam["JetBrainsMono Nerd Font"] = fam["Mono"]
    fam["JetBrains Mono"] = fam["Mono"]
    fam["Liberation Mono"] = fam["Mono"]
    return fam


FAMILIES = _register_fonts()


def face_for(family: str, bold: bool) -> str:
    regular, heavy = FAMILIES.get(family, FAMILIES["Manrope"])
    return heavy if bold else regular


_COVERAGE: dict[str, set[int]] = {}


def covers(font: str, ch: str) -> bool:
    """Есть ли глиф в шрифте (по charToGlyph из reportlab)."""
    table = _COVERAGE.get(font)
    if table is None:
        face = pdfmetrics.getFont(font).face
        table = set(getattr(face, "charToGlyph", {}))
        _COVERAGE[font] = table
    return ord(ch) in table


def fallback_face(font: str) -> str:
    if "Fallback" not in FAMILIES:
        return font
    regular, heavy = FAMILIES["Fallback"]
    return heavy if font.endswith("-B") else regular


def segments(s: str, font: str) -> list[tuple[str, str]]:
    """Делит строку на куски, которые рисуются разными шрифтами."""
    out: list[tuple[str, str]] = []
    current = font
    buffer = ""
    for ch in s:
        face = font if covers(font, ch) else fallback_face(font)
        if face != current:
            if buffer:
                out.append((current, buffer))
            current, buffer = face, ch
        else:
            buffer += ch
    if buffer:
        out.append((current, buffer))
    return out


def text_width(s: str, font: str, size: float, tracking: float = 0.0) -> float:
    w = sum(pdfmetrics.stringWidth(chunk, face, size) for face, chunk in segments(s, font))
    return w + tracking * max(len(s) - 1, 0)


def draw_line(c, x: float, baseline: float, s: str, font: str, size: float,
              fill, tracking: float) -> float:
    """Рисует строку, подменяя отсутствующие глифы fallback-шрифтом."""
    for face, chunk in segments(s, font):
        t = c.beginText()
        t.setTextOrigin(x, baseline)
        t.setFont(face, size)
        t.setFillColor(fill)
        t.setCharSpace(tracking or 0)
        t.textOut(chunk)
        c.drawText(t)
        x += pdfmetrics.stringWidth(chunk, face, size) + tracking * len(chunk)
    return x


# ------------------------------------------------------------------ модель
@dataclass
class TextShape:
    rect: tuple[float, float, float, float]
    text: str
    family: str = "Manrope"
    size: float = 14.0
    bold: bool = False
    color: str = "#1C2333"
    align: str = "left"
    anchor: str = "top"
    line_spacing: float = 1.2
    tracking: float = 0.0
    margins: tuple[float, float, float, float] = (0, 0, 0, 0)
    caps: bool = False


@dataclass
class Shape:
    rect: tuple[float, float, float, float]
    preset: str = "rect"
    fill: str | None = None
    line: str | None = None
    line_width: float = 1.0
    radius: float = 0.0


@dataclass
class Picture:
    rect: tuple[float, float, float, float]
    path: str


@dataclass
class Slide:
    bg: str = "#FFFFFF"
    items: list = field(default_factory=list)
    hidden: bool = False
    notes: str = ""


def parse_cmds(cmds: list[str]) -> list[Slide]:
    slides: list[Slide] = []
    slide: Slide | None = None
    current = None
    for raw in cmds:
        name, _, payload = raw.partition("=")
        try:
            p = json.loads(payload) if payload else {}
        except json.JSONDecodeError:
            continue

        if name == "slide.new":
            slide = Slide()
            slides.append(slide)
            current = None
        elif slide is None:
            continue
        elif name == "design.background":
            slide.bg = p.get("color", slide.bg)
        elif name == "slide.notes":
            slide.notes = p.get("text", "")
        elif name == "slide.hide":
            if p.get("index") == len(slides) - 1:
                slide.hidden = bool(p.get("hidden", True))
        elif name == "insert.textBox":
            current = TextShape(rect=tuple(p["rect"]), text=p.get("text", ""))
            slide.items.append(current)
        elif name == "format.font":
            if isinstance(current, TextShape):
                current.family = p.get("family", current.family)
        elif name == "format.size":
            if isinstance(current, TextShape):
                current.size = float(p.get("size", current.size))
        elif name == "format.bold":
            if isinstance(current, TextShape):
                current.bold = bool(p.get("on"))
        elif name == "format.color":
            if isinstance(current, TextShape):
                current.color = p.get("color", current.color)
        elif name == "format.align":
            if isinstance(current, TextShape):
                current.align = p.get("align", current.align)
        elif name == "format.anchor":
            if isinstance(current, TextShape):
                current.anchor = p.get("anchor", current.anchor)
        elif name == "format.lineSpacing":
            if isinstance(current, TextShape):
                current.line_spacing = float(p.get("lines", current.line_spacing))
        elif name == "format.spacing":
            if isinstance(current, TextShape):
                current.tracking = float(p.get("pt", 0.0))
        elif name == "format.caps":
            if isinstance(current, TextShape):
                current.caps = p.get("caps") == "all"
        elif name == "format.margins":
            if isinstance(current, TextShape):
                current.margins = (
                    float(p.get("left") or 0),
                    float(p.get("top") or 0),
                    float(p.get("right") or 0),
                    float(p.get("bottom") or 0),
                )
        elif name == "shape.insert":
            current = Shape(rect=tuple(p["rect"]), preset=p.get("preset", "rect"))
            slide.items.append(current)
        elif name == "shape.fill":
            if isinstance(current, Shape):
                current.fill = None if p.get("none") else p.get("color")
        elif name == "shape.line":
            if isinstance(current, Shape):
                current.line = None if p.get("none") else p.get("color")
                current.line_width = float(p.get("width") or 1.0)
        elif name == "shape.adjust":
            if isinstance(current, Shape):
                current.radius = float(p.get("value") or 0.0)
        elif name == "insert.picture":
            current = Picture(rect=tuple(p["rect"]), path=str(p.get("path", "")))
            slide.items.append(current)
        # shape.effects, file.*, design.fonts — визуально не нужны
    return slides


# ------------------------------------------------------------------ отрисовка
def color(value: str | None, default: str = "#000000"):
    if not value:
        return HexColor(default)
    return HexColor(value if value.startswith("#") else f"#{value}")


def wrap(text: str, font: str, size: float, width: float, tracking: float) -> list[str]:
    out: list[str] = []
    for para in text.split("\n"):
        if not para.strip():
            out.append("")
            continue
        words = para.split(" ")
        line = ""
        for word in words:
            probe = word if not line else f"{line} {word}"
            if text_width(probe, font, size, tracking) <= width or not line:
                line = probe
            else:
                out.append(line)
                line = word
        out.append(line)
    return out


def draw_text(c, shape: TextShape) -> list[str]:
    x, y, w, h = shape.rect
    left, top, right, bottom = shape.margins
    box_x, box_y = x + left, y + top
    box_w = max(w - left - right, 8.0)
    body = ("".join(ch.upper() if ch.isascii() else ch for ch in shape.text)
            if shape.caps else shape.text)
    font = face_for(shape.family, shape.bold)
    lines = wrap(body, font, shape.size, box_w, shape.tracking)
    line_h = shape.size * 1.2 * shape.line_spacing
    block_h = len(lines) * line_h
    problems: list[str] = []

    if block_h > (h - top - bottom) * 1.12 and body.strip():
        problems.append(f"текст выше блока ({block_h:.0f} > {h:.0f} pt): {body[:48]!r}")
    if any(text_width(ln, font, shape.size, shape.tracking) > box_w + 1 for ln in lines):
        problems.append(f"строка шире блока: {body[:48]!r}")

    if shape.anchor == "center":
        offset = (h - top - bottom - block_h) / 2
    elif shape.anchor == "bottom":
        offset = h - top - bottom - block_h
    else:
        offset = 0.0

    baseline = box_y + offset + (line_h - shape.size) / 2 + shape.size * 0.72
    for i, line in enumerate(lines):
        if not line:
            continue
        width = text_width(line, font, shape.size, shape.tracking)
        if shape.align == "center":
            tx = box_x + (box_w - width) / 2
        elif shape.align == "right":
            tx = box_x + box_w - width
        else:
            tx = box_x
        draw_line(c, tx, H - (baseline + i * line_h), line, font, shape.size,
                  color(shape.color), shape.tracking)
    return problems


def draw_shape(c, shape: Shape) -> None:
    x, y, w, h = shape.rect
    if shape.radius:
        r = shape.radius * min(w, h)
        c.roundRect(x, H - y - h, w, h, r,
                    stroke=1 if shape.line else 0, fill=1 if shape.fill else 0)
    else:
        c.rect(x, H - y - h, w, h,
               stroke=1 if shape.line else 0, fill=1 if shape.fill else 0)


def draw_picture(c, pic: Picture) -> list[str]:
    path = Path(pic.path)
    if not path.exists():
        return [f"нет картинки: {pic.path}"]
    x, y, w, h = pic.rect
    c.drawImage(str(path), x, H - y - h, width=w, height=h, mask="auto",
                preserveAspectRatio=False)
    return []


def render(slides: list[Slide], out: Path, include_hidden: bool = False) -> list[str]:
    problems: list[str] = []
    c = canvas.Canvas(str(out), pagesize=(W, H))
    visible = [s for s in slides if include_hidden or not s.hidden]
    for page, slide in enumerate(visible, start=1):
        c.setFillColor(color(slide.bg))
        c.rect(0, 0, W, H, stroke=0, fill=1)
        for item in slide.items:
            if isinstance(item, Shape):
                c.setFillColor(color(item.fill or "#FFFFFF"))
                c.setStrokeColor(color(item.line or "#000000"))
                c.setLineWidth(item.line_width)
                draw_shape(c, item)
            elif isinstance(item, Picture):
                problems += [f"слайд {page}: {p}" for p in draw_picture(c, item)]
            elif isinstance(item, TextShape):
                c.setFillColor(color(item.color))
                problems += [f"слайд {page}: {p}" for p in draw_text(c, item)]
        c.showPage()
    c.save()
    return problems


# ------------------------------------------------------------------ запуск
#: какой генератор рендерить: v3 (пересчитанный рынок/экономика) или оригинал
BUILDERS = {"v3": "build_pitch5_v3", "original": "build_pitch5"}


def load_deck(builder: str = "v3"):
    """Собирает Deck их же кодом, подменив только отсутствующие шрифты."""
    sys.path.insert(0, str(ROOT))
    import importlib  # noqa: PLC0415

    import build_deck as bd  # noqa: PLC0415

    bd.FONTS["mono"] = (
        "JetBrains Mono",
        str(LOCAL_FONTS / "JetBrainsMono-400.ttf"),
        str(LOCAL_FONTS / "JetBrainsMono-700.ttf"),
    )
    module = importlib.import_module(BUILDERS[builder])
    return module.build()


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--builder", choices=sorted(BUILDERS), default="v3",
                    help="v3 — с пересчётом рынка/экономики, original — как в main")
    ap.add_argument("--out", default=None)
    ap.add_argument("--all", action="store_true", help="включая скрытые слайды Q&A")
    ap.add_argument("--notes", action="store_true", help="напечатать заметки спикера")
    args = ap.parse_args()

    deck = load_deck(args.builder)
    slides = parse_cmds(deck.cmds)
    default_name = ("webscope-pitch-5min-original.pdf" if args.builder == "original"
                    else "webscope-pitch-5min-v3.pdf")
    out = Path(args.out) if args.out else ROOT / default_name
    problems = render(slides, out, include_hidden=args.all)

    visible = sum(1 for s in slides if not s.hidden)
    print(f"готово: {out}")
    print(f"слайдов: {len(slides)} (видимых {visible}, скрытых {len(slides) - visible})")
    if deck.warnings:
        print("\nпредупреждения генератора:")
        for w in deck.warnings:
            print("  -", w)
    if problems:
        print("\nпроблемы вёрстки в рендере:")
        for p in dict.fromkeys(problems):
            print("  -", p)
    if args.notes:
        print("\nзаметки:")
        for i, s in enumerate(slides, 1):
            if s.notes:
                print(f"  [{i:02d}] {s.notes}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
