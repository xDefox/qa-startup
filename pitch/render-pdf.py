#!/usr/bin/env python3
"""PPTX → PDF: рендерит деку без PowerPoint и LibreOffice.

Зачем свой рендер: в контейнерах PowerPoint нет, а `libreoffice --convert-to
pdf` тянет 400 МБ и ломает кириллицу в Manrope. Здесь читается сам PPTX
(python-pptx) и рисуется через reportlab теми же шрифтами, что в макете.

Поддерживается то, что реально есть в деке: фон слайда, плашки (заливка +
обводка), линии, картинки, текстовые блоки с выравниванием, межстрочным
интервалом, трекингом, CAPS и несколькими стилями внутри строки.

Запуск:
    python3 pitch/render-pdf.py                        # pitch-final.pptx → pitch-final.pdf
    python3 pitch/render-pdf.py --all                  # включая скрытые Q&A
    python3 pitch/render-pdf.py --in a.pptx --out b.pdf

Шрифты: pitch/assets/fonts/Manrope-*.ttf, pitch/fonts/JetBrainsMono-*.ttf,
pitch/fonts/marks.ttf (✓ ✗ →, которых нет в Manrope).
"""
from __future__ import annotations

import argparse
from io import BytesIO
from pathlib import Path

from pptx import Presentation
from reportlab.lib.colors import Color, HexColor
from reportlab.lib.utils import ImageReader
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen import canvas

ROOT = Path(__file__).resolve().parent
ASSETS = ROOT / "assets" / "fonts"
LOCAL = ROOT / "fonts"
PT = 12700.0        # EMU в пункт
ASCENT = 0.82       # доля кегля от верха строки до базовой линии
LINE_FACTOR = 1.25  # межстрочный интервал при spacing = 1.0
#: константы подобраны сверкой с их PDF (pitch-old.pdf): средняя ошибка
#: позиции слова ~0,4 pt по вертикали
TRACK_ADVANCE = True  # добавлять ли трекинг к ширине куска после отрисовки

# ------------------------------------------------------------------ шрифты
#: family в pptx → (regular, bold)
FAMILIES: dict[str, tuple[str, str]] = {
    "Manrope": ("Manrope-R", "Manrope-B"),
    "Mono": ("Mono-R", "Mono-B"),
}
FACE_FILE = {
    "Manrope-R": ASSETS / "Manrope-Regular.ttf",
    "Manrope-B": ASSETS / "Manrope-Bold.ttf",
    "Mono-R": LOCAL / "JetBrainsMono-400.ttf",
    "Mono-B": LOCAL / "JetBrainsMono-700.ttf",
    "Marks": LOCAL / "marks.ttf",
}
ALIASES = {
    "JetBrainsMono Nerd Font": "Mono",
    "JetBrains Mono": "Mono",
    "Liberation Mono": "Mono",
    "Noto Sans": "Manrope",
    "Noto Serif": "Manrope",
}

for _face, _path in FACE_FILE.items():
    if _path.exists():
        pdfmetrics.registerFont(TTFont(_face, str(_path)))

_COVERAGE: dict[str, set[int]] = {}


def covers(face: str, ch: str) -> bool:
    table = _COVERAGE.get(face)
    if table is None:
        table = set(getattr(pdfmetrics.getFont(face).face, "charToGlyph", {}))
        _COVERAGE[face] = table
    return ord(ch) in table


def segments(s: str, face: str) -> list[tuple[str, str]]:
    """Делит строку на куски под разные шрифты (✓ ✗ живут в marks.ttf)."""
    out: list[tuple[str, str]] = []
    cur, buf = face, ""
    for ch in s:
        use = face if covers(face, ch) else "Marks"
        if use != cur:
            if buf:
                out.append((cur, buf))
            cur, buf = use, ch
        else:
            buf += ch
    if buf:
        out.append((cur, buf))
    return out


def text_width(s: str, face: str, size: float, tracking: float = 0.0) -> float:
    width = sum(pdfmetrics.stringWidth(part, f, size) for f, part in segments(s, face))
    return width + tracking * max(len(s) - 1, 0)


def draw_line(c, x: float, baseline: float, s: str, face: str, size: float,
              fill: Color, tracking: float) -> None:
    for part_face, part in segments(s, face):
        t = c.beginText()
        t.setTextOrigin(x, baseline)
        t.setFont(part_face, size)
        t.setFillColor(fill)
        t.setCharSpace(tracking or 0)
        t.textOut(part)
        c.drawText(t)
        x += pdfmetrics.stringWidth(part, part_face, size)
        if TRACK_ADVANCE:
            x += tracking * len(part)


# ------------------------------------------------------------------ стили
def pt(value) -> float:
    return float(value) / PT if value is not None else 0.0


def rgb(color_format, default: str = "#FFFFFF") -> Color:
    try:
        if color_format.type is not None and color_format.rgb is not None:
            return HexColor(f"#{color_format.rgb}")
    except (AttributeError, TypeError):
        pass
    return HexColor(default)


def run_style(run) -> dict:
    font = run.font
    family = ALIASES.get(font.name or "", font.name or "Manrope")
    regular, heavy = FAMILIES.get(family, FAMILIES["Manrope"])
    size = font.size.pt if font.size else 14.0
    tracking = 0.0
    caps = False
    rpr = font._rPr
    if rpr is not None:
        if rpr.get("spc"):
            tracking = float(rpr.get("spc")) / 100.0
        if rpr.get("cap") == "all":
            caps = True
    return {
        "face": heavy if font.bold else regular,
        "size": size,
        "tracking": tracking,
        "caps": caps,
        "color": rgb(font.color, "#1C2333"),
    }


def paragraph_line_height(paragraph, size: float) -> float:
    spacing = paragraph.line_spacing
    factor = float(spacing) if isinstance(spacing, float) else 1.0
    return size * LINE_FACTOR * factor


# ------------------------------------------------------------------ текст
def space_style(paragraph) -> dict:
    for run in paragraph.runs:
        if run.text:
            return run_style(run)
    return run_style(paragraph.runs[0]) if paragraph.runs else {
        "face": "Manrope-R", "size": 14.0, "tracking": 0.0,
        "caps": False, "color": HexColor("#1C2333")}


def layout_paragraph(paragraph, box_w: float) -> tuple[list[list[tuple[str, dict]]], float]:
    """Раскладывает абзац по строкам. Возвращает строки и высоту абзаца."""
    words: list[tuple[str, dict]] = []
    for run in paragraph.runs:
        style = run_style(run)
        piece = run.text.upper() if style["caps"] else run.text
        for word in piece.split(" "):
            if word:
                words.append((word, style))

    size = max((st["size"] for _, st in words), default=14.0)
    line_h = paragraph_line_height(paragraph, size)
    gap_style = space_style(paragraph)
    space_w = text_width(" ", gap_style["face"], gap_style["size"],
                         gap_style["tracking"])

    lines: list[list[tuple[str, dict]]] = []
    line: list[tuple[str, dict]] = []
    width = 0.0
    for word, style in words:
        w = text_width(word, style["face"], style["size"], style["tracking"])
        if line and width + space_w + w > box_w + 0.5:
            lines.append(line)
            line, width = [], 0.0
        if line:
            line.append((" ", style))
            width += space_w
        line.append((word, style))
        width += w
    lines.append(line)
    return lines, len(lines) * line_h


def draw_text_frame(c, shape) -> list[str]:
    tf = shape.text_frame
    x, y = pt(shape.left), pt(shape.top)
    w, h = pt(shape.width), pt(shape.height)
    left, right = pt(tf.margin_left), pt(tf.margin_right)
    top, bottom = pt(tf.margin_top), pt(tf.margin_bottom)
    box_w = max(w - left - right, 1.0)

    body = tf.text
    if not body.strip():
        return []

    laid = [(p, *layout_paragraph(p, box_w)) for p in tf.paragraphs]
    block_h = sum(height for _, _, height in laid)

    anchor = tf.vertical_anchor
    if anchor is not None and anchor.value == 3:      # MIDDLE
        offset = (h - top - bottom - block_h) / 2
    elif anchor is not None and anchor.value == 4:    # BOTTOM
        offset = h - top - bottom - block_h
    else:
        offset = 0.0

    problems: list[str] = []
    if block_h > (h - top - bottom) * 1.12:
        problems.append(f"текст выше блока ({block_h:.0f} > {h:.0f} pt): {body[:48]!r}")

    cursor = y + top + offset
    for paragraph, lines, height in laid:
        size = max((run.font.size.pt for run in paragraph.runs if run.font.size),
                   default=14.0)
        line_h = height / max(len(lines), 1)
        for line in lines:
            width = sum(text_width(w_, st["face"], st["size"], st["tracking"])
                        + (st["tracking"] if i else 0)
                        for i, (w_, st) in enumerate(line))
            align = paragraph.alignment
            if align is not None and align.value == 2:      # CENTER
                tx = x + left + (box_w - width) / 2
            elif align is not None and align.value == 3:    # RIGHT
                tx = x + left + box_w - width
            else:
                tx = x + left
            baseline = cursor + (line_h - size) / 2 + size * ASCENT
            for word, style in line:
                if word != " ":
                    draw_line(c, tx, 540.0 - baseline, word, style["face"],
                              style["size"], style["color"], style["tracking"])
                tx += text_width(word, style["face"], style["size"], style["tracking"])
            cursor += line_h
    return problems


# ------------------------------------------------------------------ фигуры
def draw_autoshape(c, shape) -> None:
    x, y = pt(shape.left), pt(shape.top)
    w, h = pt(shape.width), pt(shape.height)
    try:
        has_fill = shape.fill.type is not None and shape.fill.type.value == 1
    except (AttributeError, TypeError):
        has_fill = False
    try:
        stroke = shape.line.fill.type is not None and shape.line.fill.type.value == 1
    except (AttributeError, TypeError):
        stroke = False
    if stroke:
        c.setStrokeColor(rgb(shape.line.color, "#000000"))
        c.setLineWidth(pt(shape.line.width) or 1.0)
    if has_fill:
        c.setFillColor(rgb(shape.fill.fore_color, "#FFFFFF"))
    if not has_fill and not stroke:
        return
    c.rect(x, 540.0 - y - h, w, h,
           stroke=1 if stroke else 0, fill=1 if has_fill else 0)


def draw_connector(c, shape) -> None:
    x, y = pt(shape.left), pt(shape.top)
    w, h = pt(shape.width), pt(shape.height)
    x2, y2 = x + w, y + h
    if shape._element.spPr.xfrm.get("flipH") == "1":
        x, x2 = x2, x
    if shape._element.spPr.xfrm.get("flipV") == "1":
        y, y2 = y2, y
    try:
        c.setStrokeColor(rgb(shape.line.color, "#000000"))
    except AttributeError:
        c.setStrokeColor(HexColor("#000000"))
    c.setLineWidth(pt(shape.line.width) or 1.0)
    c.line(x, 540.0 - y, x2, 540.0 - y2)


def draw_picture(c, shape) -> list[str]:
    try:
        blob = shape.image.blob
    except (AttributeError, ValueError):
        return ["картинка без данных"]
    x, y = pt(shape.left), pt(shape.top)
    w, h = pt(shape.width), pt(shape.height)
    reader = ImageReader(BytesIO(blob))
    c.drawImage(reader, x, 540.0 - y - h, width=w, height=h, mask="auto")
    return []


# ------------------------------------------------------------------ рендер
def render(src: Path, out: Path, include_hidden: bool = False) -> list[str]:
    prs = Presentation(str(src))
    width, height = pt(prs.slide_width), pt(prs.slide_height)
    problems: list[str] = []
    c = canvas.Canvas(str(out), pagesize=(width, height))
    c.setTitle(src.stem)

    visible = [s for s in prs.slides if include_hidden or s._element.get("show") != "0"]
    for number, slide in enumerate(visible, start=1):
        try:
            bg = rgb(slide.background.fill.fore_color, "#FFFFFF")
        except (AttributeError, TypeError, ValueError):
            bg = HexColor("#FFFFFF")
        c.setFillColor(bg)
        c.rect(0, 0, width, height, stroke=0, fill=1)

        for shape in slide.shapes:
            kind = str(shape.shape_type)
            if shape.has_text_frame and shape.shape_type is not None \
                    and "AUTO_SHAPE" in kind:
                draw_autoshape(c, shape)
            if "PICTURE" in kind:
                problems += [f"слайд {number}: {p}" for p in draw_picture(c, shape)]
            elif "LINE" in kind:
                draw_connector(c, shape)
            if shape.has_text_frame:
                problems += [f"слайд {number}: {p}"
                             for p in draw_text_frame(c, shape)]
        c.showPage()
    c.save()
    return problems


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--in", dest="src", default=str(ROOT / "pitch-final.pptx"))
    ap.add_argument("--out", dest="out", default=str(ROOT / "pitch-final.pdf"))
    ap.add_argument("--all", action="store_true", help="включая скрытые слайды Q&A")
    args = ap.parse_args()

    src, out = Path(args.src), Path(args.out)
    if not src.exists():
        raise SystemExit(f"нет файла {src} — сначала python3 pitch/build-pitch.py")
    problems = render(src, out, include_hidden=args.all)
    total = len(Presentation(str(src)).slides._sldIdLst)
    visible = total if args.all else None
    print(f"готово: {out}")
    print(f"слайдов: {total}" + (f" (рендер {visible})" if visible else " (скрытые Q&A пропущены)"))
    if problems:
        print("\nпроблемы вёрстки:")
        for p in dict.fromkeys(problems):
            print("  -", p)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
