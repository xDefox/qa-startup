from pptx import Presentation
from pptx.util import Inches, Pt
from pptx.enum.text import PP_ALIGN, MSO_ANCHOR
from pptx.enum.shapes import MSO_SHAPE
from pptx.dml.color import RGBColor

prs = Presentation()
prs.slide_width = Inches(13.333)
prs.slide_height = Inches(7.5)
BLANK = prs.slide_layouts[6]

BG = RGBColor(0xF6, 0xF7, 0xF9)
INK = RGBColor(0x1C, 0x23, 0x33)
ACCENT = RGBColor(0x25, 0x63, 0xEB)
FONT = 'Manrope'
NUMFONT = 'JetBrainsMono Nerd Font'


def base(s):
    sh = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, 0, 0, prs.slide_width, prs.slide_height)
    sh.fill.solid(); sh.fill.fore_color.rgb = BG; sh.line.fill.background()


def line(s, l, t, w):
    sh = s.shapes.add_shape(MSO_SHAPE.RECTANGLE, Inches(l), Inches(t), Inches(w), Inches(0.008))
    sh.fill.background(); sh.line.color.rgb = INK; sh.line.width = Pt(1)


def T(s, text, l, t, w, h, size, bold=False, font=FONT, color=INK, align=PP_ALIGN.LEFT, italic=False):
    tb = s.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.word_wrap = True
    tf.vertical_anchor = MSO_ANCHOR.TOP
    p = tf.paragraphs[0]
    p.alignment = align
    r = p.add_run()
    r.text = text
    r.font.name = font
    r.font.size = Pt(size)
    r.font.bold = bold
    r.font.italic = italic
    r.font.color.rgb = color
    return tb


def big(s, text, l, t, w, h, size=64, color=ACCENT):
    tb = s.shapes.add_textbox(Inches(l), Inches(t), Inches(w), Inches(h))
    tf = tb.text_frame
    tf.vertical_anchor = MSO_ANCHOR.MIDDLE
    tf.word_wrap = True
    p = tf.paragraphs[0]
    r = p.add_run()
    r.text = text
    r.font.name = NUMFONT
    r.font.size = Pt(size)
    r.font.bold = True
    r.font.color.rgb = color
    return tb


def badge(s, text, top=0.5):
    T(s, text, 0.89, top, 9.72, 0.16, 9.5, True, NUMFONT, INK, PP_ALIGN.LEFT)


def addline(s):
    line(s, 0.89, 0.72, 11.56)


def slide():
    s = prs.slides.add_slide(BLANK)
    base(s)
    return s


def sp(s, text, l, t, w, h, size=12, color=INK):
    T(s, text, l, t, w, h, size, False, FONT, color)


# S1
s = slide(); addline(s)
badge(s, 'SPACE UNIVERSITY / ПИТЧ / 30.11.2026')
T(s, 'Сайт ломается тихо.', 0.89, 2.0, 11.56, 1.2, 48, True)
T(s, 'Давайте слышать это первыми.', 0.89, 3.0, 11.56, 1.0, 36, True)
T(s, 'WebScope — детерминированный движок веб-QA: проверяем, что сайт реально работает.', 0.89, 4.6, 11.56, 0.6, 16)
T(s, 'ВГТУ · Беларусь · 2026', 0.89, 6.5, 11.56, 0.3, 11)

# S2
s = slide(); addline(s)
badge(s, '02 / ПРОБЛЕМА')
T(s, 'Сайт открывается. | Заявка — нет.', 0.89, 1.3, 11.56, 1.2, 34, True)
T(s, 'Владелец узнаёт о поломке последним: из жалобы клиента или просевшей выручки.', 0.89, 2.6, 11.56, 0.4, 14)
big(s, '74%', 0.89, 2.9, 3.47, 0.7, 64, ACCENT)
T(s, 'из 65 ответивших ловили неработающий объект на сайте (48 человек)', 0.89, 3.9, 11.56, 0.4, 12)
T(s, 'Ни один сбой не виден по «сайт открывается».', 5.2, 2.6, 7.5, 0.3, 12)

# S3
s = slide(); addline(s)
badge(s, '03 / РЕШЕНИЕ')
T(s, 'Открываем сайт как клиент.', 0.89, 1.2, 11.56, 1.2, 32, True)
T(s, 'Проверяем, что сайт может сделать: клики, формы, заявки, ошибки.', 0.89, 2.5, 11.56, 0.4, 14)
T(s, '01', 0.89, 2.9, 3.0, 0.5, 14, True, NUMFONT)
T(s, 'Обходим сайт', 1.32, 2.9, 3.5, 0.3, 12)
T(s, 'Главная, каталог, контакты — как пользователь.', 4.79, 2.9, 5.0, 0.3, 12)
T(s, '02', 5.13, 2.9, 3.0, 0.5, 14, True, NUMFONT)
T(s, 'Проверяем в браузере', 5.66, 2.9, 3.5, 0.3, 12)
T(s, 'Клики, формы, консоль, сеть, мобильная вёрстка.', 9.05, 2.9, 3.5, 0.3, 12)
T(s, '03', 8.89, 2.9, 3.0, 0.5, 14, True, NUMFONT)
T(s, 'Показываем отчёт', 9.42, 2.9, 3.5, 0.3, 12)
T(s, 'Оценка 0–100, проблемы и три первых действия.', 12.79, 2.9, 2.5, 0.3, 12)
T(s, 'Не «доступность 74%», а «кнопку #cta нельзя нажать: её перекрывает .cookie».', 0.89, 4.6, 11.56, 0.6, 14, False, FONT, INK, PP_ALIGN.LEFT, True)

# S4
s = slide(); addline(s)
badge(s, '04 / ПОДТВЕРЖДЕНИЕ')
T(s, 'Боль подтверждается. Платить готовы.', 0.89, 1.2, 11.56, 1.2, 32, True)
T(s, 'Опрос 09–16.11.2026 · 69 ответов.', 0.89, 2.5, 11.56, 0.4, 12)
big(s, '74%', 0.89, 2.9, 3.47, 0.7, 64, ACCENT)
T(s, 'ловили неработающий объект на сайте (48 из 65)', 0.89, 3.9, 11.56, 0.4, 12)
big(s, '70%', 4.83, 2.9, 3.47, 0.7, 64, ACCENT)
T(s, 'готовы платить (28 из 40); цена Starter $19 в вилке.', 4.83, 3.9, 5.8, 0.4, 12)

# S5
s = slide(); addline(s)
badge(s, '05 / ЦЕЛЕВАЯ АУДИТОРИЯ')
T(s, 'Кому мы продаём.', 0.89, 1.2, 11.56, 1.2, 32, True)
T(s, 'Владелец сайта без технической команды.', 0.89, 2.5, 11.56, 0.4, 14)
T(s, 'Кто: малый бизнес и ИП, 25–45 лет', 0.89, 3.1, 6.0, 0.3, 12)
T(s, 'Сайт: лендинг, магазин, визитка на Tilda / WordPress', 0.89, 3.5, 6.0, 0.3, 12)
T(s, 'Команда: разработчика нет — делал фрилансер', 0.89, 3.9, 6.0, 0.3, 12)
T(s, 'Деньги: платит из личных; подписка $19–59/мес или пакет', 0.89, 4.3, 6.0, 0.3, 12)
T(s, 'Задача: заявки с сайта; узнать о поломке до клиента', 0.89, 4.7, 6.0, 0.3, 12)
T(s, '«Сайт вроде работает. Но заявок нет — и я не знаю почему»', 7.0, 2.6, 7.5, 0.3, 18, False, FONT, INK, PP_ALIGN.LEFT, True)

# S6
s = slide(); addline(s)
badge(s, '06 / КОНКУРЕНТЫ')
T(s, 'Сравнение по возможностям.', 0.89, 1.2, 11.56, 1.2, 32, True)
T(s, 'Что умеет каждый инструмент.', 0.89, 2.5, 11.56, 0.4, 14)
T(s, 'webscope — клики, формы, диффы, ТЗ: ✓ непрерывность', 0.89, 3.1, 11.56, 0.3, 14, False, NUMFONT)
T(s, 'Lighthouse — разовый: ✗ — нет диффов, нет готовых ТЗ', 3.5, 3.1, 6.0, 0.3, 12)
T(s, 'Uptime — только сервер: ✓ — есть пинг, ✗ — нет кликов/форм', 9.5, 3.1, 6.0, 0.3, 12)

# S7
s = slide(); addline(s)
badge(s, '07 / УТП')
T(s, 'Не ещё один аудит. Непрерывность.', 0.89, 1.2, 11.56, 1.2, 32, True)
T(s, 'Отчёт устаревает на следующий день. Наблюдение — нет.', 0.89, 2.5, 11.56, 0.4, 14)
T(s, 'Детерминированный движок', 0.89, 3.1, 3.5, 0.3, 14, False, NUMFONT)
T(s, 'Без LLM в ядре; не выдумываем находки — доказательства в браузере.', 3.5, 3.1, 6.0, 0.3, 12)
T(s, 'Дифф после релиза', 6.3, 3.1, 3.5, 0.3, 14, False, NUMFONT)
T(s, 'Видно, что сломалось с прошлого прогона.', 9.6, 3.1, 6.0, 0.3, 12)
T(s, 'Готовое ТЗ', 0.89, 5.5, 3.5, 0.3, 14, False, NUMFONT)
T(s, 'Для разработчика или AI-агента.', 4.2, 5.5, 6.0, 0.3, 12)

# S8
s = slide(); addline(s)
badge(s, '08 / РЫНОК')
T(s, 'Рынок в деньгах.', 0.89, 1.2, 11.56, 1.2, 32, True)
T(s, 'Оценка сверху, чтобы не обещать миллиарды.', 0.89, 2.5, 11.56, 0.4, 14)
T(s, 'TAM $274 млн/год — 1,2 млн сайтов WP+Tilda в РФ (оценка Inclient 2026)', 0.89, 3.1, 5.5, 0.3, 12)
T(s, 'SAM $57 млн/год — 250 тыс. сайтов принимают заявки (оценка ~20%)', 3.5, 3.1, 5.5, 0.3, 12)
T(s, 'SOM $18 тыс. ARR — 80 платящих аккаунтов к дек. 2027 (сценарий, не прогноз)', 9.5, 3.1, 5.5, 0.3, 12)

# S9
s = slide(); addline(s)
badge(s, '09 / ЭКОНОМИКА')
T(s, 'MVP уже работает. Запуск — в бюджете, а не в планах.', 0.89, 1.2, 11.56, 1.2, 28, True)
T(s, 'Биллинг — roadmap. Цены и метрики — до налогов.', 0.89, 2.6, 11.56, 0.4, 12)
big(s, '$19', 0.89, 2.9, 3.47, 0.7, 48, ACCENT)
T(s, 'Starter: 200 находок · 5 сайтов · Watchdog · диффы', 0.89, 3.5, 3.47, 0.3, 12)
big(s, '$29 / 10', 4.83, 2.9, 3.47, 0.7, 48, ACCENT)
T(s, 'Пакет-вход: ~$2,90 за проверку, без подписки', 4.83, 3.5, 3.47, 0.3, 12)
big(s, '$150', 8.69, 2.9, 3.47, 0.7, 48, ACCENT)
T(s, 'Постоянные: до налогов; после налогов — ниже.', 8.69, 3.5, 3.47, 0.3, 12)
T(s, '10 платящих пилотов → 80 подписок к дек. 2027 → MRR $1 520 (до налогов; сценарий, не прогноз).', 0.89, 5.0, 11.56, 0.5, 12)

# S10
s = slide(); addline(s)
badge(s, '10 / ROADMAP')
T(s, 'От пилота к первым платежам.', 0.89, 1.2, 11.56, 1.2, 32, True)
T(s, 'Честный порядок; всё — до налогов, гипотезы проверяем на пилоте.', 0.89, 2.5, 11.56, 0.4, 14)
T(s, 'Сейчас: MVP · 8 модулей · scoring | дифф + алерты · scheduler | hardening · прод-стенд · 364 теста · CI+security', 0.89, 3.5, 5.5, 0.3, 12)
T(s, '0–2 нед.: биллинг, лимиты, Free=5, юридика, налоги, оферта, провайдер', 0.89, 4.3, 5.5, 0.3, 12)
T(s, '2–6 нед.: Watchdog, 10 платящих пилотов, fixed_findings ≥60%, FP<10%, retention, 2-й круг', 0.89, 5.1, 5.5, 0.3, 12)
T(s, 'Дальше: изоляция сайтов ·_roles | агентства · Pro/Business · MCP / API · EAA-отчёт | analytics · сценарий, не прогноз', 0.89, 5.9, 5.5, 0.3, 12)

# S11
s = slide(); addline(s)
badge(s, '11 / КОМАНДА И КОНТАКТЫ')
T(s, 'Связаться напрямую.', 0.89, 1.2, 11.56, 1.2, 32, True)
T(s, 'Демо, код и пилот — по запросу. Отвечаю сам.', 0.89, 2.5, 11.56, 0.4, 14)
T(s, 'Мещеряк Владислав', 0.89, 3.1, 3.5, 0.3, 16, True, NUMFONT)
T(s, 'Основатель и разработчик. Сам делаю продукт, бэкенд, QA и инфраструктуру. | Один — поэтому ставка на автоматизацию, а не на ручные проверки.', 4.2, 3.1, 7.5, 0.3, 12)

# S12
s = slide(); addline(s)
T(s, 'ФИНАЛ', 0.89, 2.2, 11.56, 1.0, 36, True)
T(s, 'Сайт ломается тихо. | Давайте слышать это первыми.', 0.89, 4.2, 11.56, 0.5, 22, True)
T(s, 'webscope · 30.11.2026', 0.89, 5.2, 5.5, 0.3, 14, False, NUMFONT)
T(s, 'celerval5@gmail.com · @WhatMeIsLove', 7.5, 5.2, 5.5, 0.3, 14, False, NUMFONT)

out = '/data/Work/qa-startup/pitch/webscope-pitch-5min-final2.pptx'
prs.save(out)
print('saved', out, 'slides:', len(prs.slides))