"""Rework of webscope-pitch-5min.pptx based on audit patch."""
from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE

SRC = '/data/Work/qa-startup/pitch/webscope-pitch-5min.pptx'
OUT = '/data/Work/qa-startup/pitch/webscope-pitch-5min-final.pptx'

prs = Presentation(SRC)
W, H = Inches(13.333), Inches(7.5)


def clear_slide(slide):
    spTree = slide.shapes._element
    for child in list(spTree):
        spTree.remove(child)


def bg(slide):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, H)
    sh.fill.solid()
    sh.fill.fore_color.rgb = None  # placeholder
    return sh


def textbox(slide, text, left, top, width, height, size, bold=False, font='Manrope',
            color=None, align=PP_ALIGN.LEFT, anchor=MSO_ANCHOR.TOP, italic=False):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = anchor
    tf.margin_left = tf.margin_right = tf.margin_top = tf.margin_bottom = 0
    p = tf.paragraphs[0]
    p.alignment = align
    run = p.add_run()
    run.text = text
    run.font.name = font
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    return tb


def line(slide, left, top, width, color=None):
    sh = slide.shapes.add_shape(MSO_SHAPE.RECTANGLE, left, top, width, Inches(0.01))
    sh.fill.solid()
    sh.fill.fore_color.rgb = color or None
    sh.line.fill.background()
    return sh


# ---------------- SLIDE 9 (Economy) ----------------
s9 = prs.slides[8]
clear_slide(s9)

# background
bgs = list(s9.shapes)
# add background rect
sh = s9.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, H)
from pptx.dml.color import RGBColor
sh.fill.solid()
sh.fill.fore_color.rgb = RGBColor(0xF6, 0xF7, 0xF9)
sh.line.fill.background()

textbox(s9, '09 / ЭКОНОМИКА', Inches(0.89), Inches(0.44), Inches(9.72), Inches(0.16), 9.5, bold=True)
line(s9, Inches(0.89), Inches(0.72), Inches(11.56), RGBColor(0x1C, 0x23, 0x33))

textbox(s9, 'MVP уже работает.\nЗапуск — в бюджете, а не в планах.',
        Inches(0.89), Inches(0.94), Inches(11.56), Inches(1.1), 30, bold=True)
textbox(s9, 'Биллинг — roadmap. Цены и метрики — до налогов.',
        Inches(0.89), Inches(2.1), Inches(11.56), Inches(0.25), 11.5)

# three big stats
def big_stat(slide, text, left, top, width, height, size=42):
    tb = slide.shapes.add_textbox(left, top, width, height)
    tf = tb.text_frame
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    p = tf.paragraphs[0]
    run = p.add_run()
    run.text = text
    run.font.name = 'JetBrainsMono Nerd Font'
    run.font.size = Pt(size)
    return tb

big_stat(s9, '$19', Inches(0.89), Inches(2.5), Inches(3.47), Inches(0.8))
big_stat(s9, '$29', Inches(4.83, ), Inches(2.5), Inches(3.47), Inches(0.8))
big_stat(s9, '$150', Inches(8.69, ), Inches(2.5), Inches(3.47), Inches(0.8))

for t, txt, l, top in [
    ('$19 / мес', 'Starter: 200 находок · 5 сайтов · Watchdog · диффы', Inches(0.89), Inches(3.5)),
    ('$29 / 10 проверок', 'Пакет-вход: ~$2,90 за проверку, без подписки', Inches(4.83), Inches(3.5)),
    ('$150 / мес', 'Постоянные: до налогов; после налогов — ниже', Inches(8.69), Inches(3.5)),
]:
    textbox(s9, txt, l, top, Inches(3.47), Inches(0.7), 12.5)

textbox(s9, '10 платящих пилотов → 80 подписок к дек. 2027 → MRR $1 520 (до налогов; сценарий, не прогноз).',
        Inches(0.89), Inches(4.5), Inches(11.56), Inches(0.5), 11.5)
textbox(s9, 'Цены в USD, оплата BYN + USD. BYN — roadmap.',
        Inches(0.89), Inches(5.15), Inches(11.56), Inches(0.4), 10)

# ---------------- SLIDE 10 (Roadmap) ----------------
s10 = prs.slides[9]
for shp in list(s10.shapes):
    if shp.has_text_frame and 'ask $800' in shp.text_frame.text:
        tf = shp.text_frame
        tf.clear()
        p = tf.paragraphs[0]
        r = p.add_run()
        r.text = 'ДАЛЬШЕ\nизоляция сайтов · роли | агентства · Pro/Business | MCP / API · EAA-отчёт | analytics · платящие пилоты · MRR-сценарий'
        r.font.name = 'Manrope'
        r.font.size = Pt(9.5)

# ---------------- INSERT REPORT SLIDE AFTER SLIDE 3 (idx 2) ----------------
report = prs.slides.add_slide(prs.slide_layouts[6])
from pptx.dml.color import RGBColor as _RGB
rsh = report.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, W, H)
rsh.fill.solid()
rsh.fill.fore_color.rgb = _RGB(0xF6, 0xF7, 0xF9)
rsh.line.fill.background()

textbox(report, '03.5 / ОТЧЁТ', Inches(0.89), Inches(0.44), Inches(9.72), Inches(0.16), 9.5, bold=True)
rs = report.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(0.89), Inches(0.72), Inches(11.56), Inches(0.01))
rs.fill.solid()
rs.fill.fore_color.rgb = _RGB(0x1C, 0x23, 0x33)
rs.line.fill.background()

textbox(report, 'Отчёт, который говорит, что делать.',
        Inches(0.89), Inches(0.94), Inches(11.56), Inches(1.1), 30, bold=True)
textbox(report, 'Оценка 0–100 + проблемы с селекторами и «что делать».',
        Inches(0.89), Inches(2.1), Inches(11.56), Inches(0.25), 11.5)

textbox(report, '🔴 КРИТИЧНО: кнопку #cta нельзя нажать — перекрывает .cookie',
        Inches(0.89), Inches(2.6), Inches(11.56), Inches(0.4), 16, bold=True)
textbox(report, '   Селектор: #cta · Что делать: поднять z-index',
        Inches(0.89), Inches(3.05), Inches(11.56), Inches(0.35), 12)
textbox(report, '🟡 СЕРЬЁЗНО: форма отправляется в пустоту',
        Inches(0.89), Inches(3.5), Inches(11.56), Inches(0.4), 14)
textbox(report, '📋 Готовое ТЗ для разработчика / AI-агента',
        Inches(0.89), Inches(3.95), Inches(11.56), Inches(0.4), 14)
textbox(report, '→ Открывается по ссылке, без установки',
        Inches(0.89), Inches(4.4), Inches(11.56), Inches(0.4), 12)

# ---------------- SAVE ----------------
prs.save(OUT)
print('saved', OUT, 'slides:', len(prs.slides))
