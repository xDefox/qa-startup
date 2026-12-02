#!/usr/bin/env python3
"""Форк build_pitch5.py: те же 12 слайдов, но пересчитан рынок и экономика.

Оригинал НЕ тронут — лежит рядом как pitch/build_pitch5.py (коммит df20762).
Этот файл отличается только двумя слайдами и заметками к ним:

  слайд 08 — рынок от реальных доменов: 157 430 .by+.бел (beCloud, 07.2026),
             SAM ~39 тыс. сайтов / ~$8,8 млн, SOM 0,2% вместо 0,03% от надутого TAM;
  слайд 09 — экономика по ставкам: $16,69 = $19 − 2,4% beAcquiring − 10% НПД,
             постоянные $60, безубыточность 4 клиента, отдельно вариант ИП с ФСЗН.

Запуск без deckcraft-cli (рекомендуется):
    python3 pitch/render_deck.py                  # v3 по умолчанию
    python3 pitch/render_deck.py --builder original

Запуск через CLI (создаёт СВОИ файлы, оригиналы не перезаписывает):
    python3 pitch/build_pitch5_v3.py
    → pitch/webscope-pitch-5min-v3.deckcraft + .pptx + .pdf
"""
from __future__ import annotations

import subprocess
import sys
from pathlib import Path

from PIL import Image

import build_deck as bd

ROOT = Path(__file__).resolve().parent
OUT = ROOT / "webscope-pitch-5min-v3"
CLI = bd.CLI
IMG = ROOT / "assets" / "pitch5"

# ---------------------------------------------------------------- палитра
# Тёплая бумага + глубокий зелёный. Красный — только серьёзность.
INK = "#16211F"
PAPER = "#FFFFFF"
SOFT = "#F4F1EA"
SAND = "#E9E2D4"
LINE = "#DED8CC"
LINE_SOFT = "#EAE4D8"
MUTED = "#5B6663"
LABEL = "#5B6663"
ACCENT = "#0E6B5C"
ACCENT_SOFT = "#DCEBE6"
ACCENT_DARK = "#7FD1C0"
CORAL = "#C2412D"
CORAL_SOFT = "#F6DDD6"
CRITICAL = "#B42318"
SERIOUS = "#B45309"
MODERATE = "#B45309"
MINOR = "#8A9490"
OK = "#0E6B5C"
WHITE = "#FFFFFF"
DARK_BG = "#0B1F1C"
DARK_CARD = "#132B27"
DARK_BODY = "#F4F1E9"
DARK_MUTED = "#A9B6B1"
DARK_LINE = "#24403A"
RED_ON_DARK = ACCENT_DARK
ACCENT_HOVER = "#0B5A4E"

W, H, M = bd.W, bd.H, bd.M

# ---------------------------------------------------------------- типографика
_FONTS = ROOT / "assets" / "fonts"
bd.FONTS["sans"] = (
    "Manrope",
    str(_FONTS / "Manrope-Regular.ttf"),
    str(_FONTS / "Manrope-Bold.ttf"),
)
bd.FONTS["serif"] = bd.FONTS["sans"]
_JB_MONO = Path("/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Regular.ttf")
if _JB_MONO.exists():
    bd.FONTS["mono"] = (
        "JetBrainsMono Nerd Font",
        str(_JB_MONO),
        "/usr/share/fonts/TTF/JetBrainsMonoNerdFont-Bold.ttf",
    )

# ---------------------------------------------------------------- логотип
LOGO_LIGHT = IMG / "logo-light.png"
LOGO_DARK = IMG / "logo-dark.png"
with Image.open(LOGO_LIGHT) as _logo:
    LOGO_ASPECT = _logo.width / _logo.height


def logo_picture(d: bd.Deck, path: Path, x: float, y: float, height: float) -> float:
    width = height * LOGO_ASPECT
    d.add("insert.picture", {"path": str(path), "rect": [x, y, width, height]})
    return width


def light(d: bd.Deck, notes: str) -> None:
    """Светлый слайд: тёплая бумага без «страницы в странице»."""
    d.new_slide(SOFT, notes=notes)


def dark(d: bd.Deck, notes: str) -> None:
    d.new_slide(DARK_BG, notes=notes)


def page_no(d: bd.Deck, dark_theme: bool = False) -> None:
    d.text(
        f"{d.page:02d} / {bd.TOTAL}",
        (W - M - 90, 508, 90, 12),
        9,
        DARK_MUTED if dark_theme else LABEL,
        align="right",
        font="mono",
        line=1.0,
    )


def qa_footer(d: bd.Deck) -> None:
    d.text("webscope  ·  Q&A", (M, 508, 320, 12), 9.5, LABEL, font="sans", line=1.0)
    d.text(
        "скрытый слайд",
        (W - M - 120, 508, 120, 12),
        9,
        LABEL,
        align="right",
        font="mono",
        line=1.0,
    )


def chip(
    d: bd.Deck,
    text: str,
    x: float,
    y: float,
    w: float,
    fill: str = ACCENT_SOFT,
    color: str = ACCENT,
    size: float = 10.5,
    h: float = 24,
) -> None:
    d.card((x, y, w, h), fill=fill, line_color=fill, radius=0.5, shadow=False)
    d.text(
        text,
        (x + 10, y + (h - size * 1.1) / 2, w - 20, size * 1.1),
        size,
        color,
        True,
        align="center",
        line=1.0,
        warn=False,
    )


def stat(
    d: bd.Deck,
    value: str,
    label: str,
    x: float,
    y: float,
    w: float,
    size: float = 64,
    color: str = ACCENT,
    label_size: float = 13,
) -> None:
    d.text(value, (x, y, w, size * 1.1), size, color, True, font="sans", line=1.0)
    d.text(label, (x, y + size * 1.05 + 4, w, 64), label_size, MUTED, line=1.3)


def build() -> bd.Deck:
    bd.TOTAL = 12
    bd.TIMINGS = [12, 34, 34, 32, 24, 22, 20, 20, 28, 24, 32, 18]

    d = bd.Deck()
    d.add("file.new", {"size": [W, H], "theme": "DeckCraft"})
    d.add("file.properties", {"title": "webscope — питч 5 минут", "author": "webscope"})
    d.add("design.fonts", {"major": "Manrope", "minor": "Manrope"})
    d.footer_logo = {
        "light": (str(LOGO_LIGHT), 9 * LOGO_ASPECT, 9),
        "dark": (str(LOGO_DARK), 9 * LOGO_ASPECT, 9),
    }
    d.add("slide.delete", {"index": 0})
    d.slide = -1

    # ------------------------------------------------------------ 1. название
    dark(
        d,
        notes=(
            "Открыть фразой: сайт ломается тихо — давайте слышать это первыми. "
            "Сразу сказать, что продукт уже работает: 8 модулей, 364 теста, отчёт "
            "за 30–60 секунд. QR ведёт на сайт продукта."
            "Дату в кикере обновить под конкретное выступление."
        ),
    )
    d.kicker("SPACE UNIVERSITY  /  ПИТЧ  /  2026", dark=True)
    d.headline(
        "Сайт ломается тихо.\nДавайте слышать это первыми.",
        size=40,
        color=WHITE,
        y=112,
    )
    d.text(
        "webscope проверяет клики, формы и заявки после каждого релиза —\n"
        "до того, как клиент уйдёт.",
        (M, 250, 580, 60),
        15,
        DARK_BODY,
        line=1.45,
    )
    proofs = [
        ("8 модулей", "в продукте"),
        ("364 теста", "CI + security"),
        ("30–60 сек", "до отчёта"),
    ]
    x = M
    for value, label in proofs:
        d.text(value, (x, 350, 180, 22), 18, ACCENT_DARK, True, font="sans", line=1.0)
        d.text(label, (x, 374, 180, 16), 10.5, DARK_MUTED, font="sans", line=1.0)
        x += 190

    qr_size = 104
    qr_x = W - M - qr_size
    qr_y = 96
    d.card(
        (qr_x - 6, qr_y - 6, qr_size + 12, qr_size + 12),
        fill=WHITE,
        line_color=DARK_LINE,
        radius=0.04,
        shadow=False,
    )
    d.add(
        "insert.picture",
        {"path": str(IMG / "qr-render.png"), "rect": [qr_x, qr_y, qr_size, qr_size]},
    )
    d.text(
        "qa-startup.onrender.com",
        (qr_x - 24, qr_y + qr_size + 10, qr_size + 48, 14),
        10,
        DARK_MUTED,
        align="center",
        font="sans",
        line=1.0,
        warn=False,
    )
    d.text(
        "сайт продукта",
        (qr_x - 54, qr_y + qr_size + 24, qr_size + 108, 14),
        9.5,
        ACCENT_DARK,
        align="center",
        font="sans",
        line=1.0,
        warn=False,
    )
    d.box((M, 456, 46, 4), CORAL)
    d.text(
        "ВГТУ  ·  Беларусь  ·  2026",
        (M, 470, 600, 16),
        10.5,
        DARK_MUTED,
        font="sans",
        line=1.0,
    )
    page_no(d, dark_theme=True)

    # ------------------------------------------------------------ 2. проблема
    light(
        d,
        notes=(
            "Проблема: сайт выглядит целым, а заявок нет. Три типовых сбоя: кнопку "
            "нельзя нажать, форма не доходит, сломалось после релиза. 74% из 65 "
            "ответивших ловили неработающий объект. Владелец узнаёт последним. "
            "Почему сейчас: сайты меняются каждую неделю, а проверяют раз в год."
        ),
    )
    d.kicker("02  /  ПРОБЛЕМА")
    d.headline("Сайт открывается.\nЗаявка — нет.", size=38)
    d.text(
        "Владелец узнаёт последним — из жалобы клиента.",
        (M, 160, 560, 22),
        14,
        MUTED,
        line=1.25,
    )
    d.text("74%", (M, 206, 280, 82), 72, ACCENT, True, font="sans", line=1.0)
    d.text(
        "сталкивались с неработающим объектом на сайте",
        (M, 292, 260, 48),
        13,
        INK,
        True,
        line=1.3,
    )
    d.text("48 из 65  ·  опрос 09–16.11.2026", (M, 348, 270, 18), 10.5, LABEL, line=1.1)

    rows = [
        ("Кнопку нельзя нажать", "Баннер или модалка перекрывает CTA."),
        ("Форма не доходит", "Ошибка JS или отправка в пустоту."),
        ("Сломалось после релиза", "Отвалился скрипт или стили."),
    ]
    x = 420
    y = 190
    for i, (title, body) in enumerate(rows):
        d.rule(x, y, 476, INK if i == 0 else LINE, 1.0)
        d.text(f"{i + 1:02d}", (x, y + 10, 28, 14), 9.5, CORAL, True, font="mono", line=1.0)
        d.text(title, (x + 40, y + 8, 430, 22), 15, INK, True, line=1.1)
        d.text(body, (x + 40, y + 32, 430, 22), 12, MUTED, line=1.25)
        y += 64

    d.card((M, 420, 832, 58), fill=SAND, line_color=SAND, radius=0.08, shadow=False)
    d.text(
        "Сайты меняются каждую неделю. Проверяют — раз в год.",
        (M + 20, 432, 792, 20),
        15,
        INK,
        True,
        line=1.1,
    )
    d.text(
        "Поэтому сбой живёт до жалобы клиента.",
        (M + 20, 454, 792, 16),
        11,
        MUTED,
        line=1.0,
    )
    d.footer()

    # ------------------------------------------------------------ 3. решение
    light(
        d,
        notes=(
            "Решение: открываем сайт как клиент. Обходим страницы, проверяем клики, "
            "формы, консоль, сеть и мобильную вёрстку, показываем отчёт и три первых "
            "действия. Слева — реальный отчёт с демо-стенда. Ключевая мысль: не "
            "«доступность 74%», а конкретная кнопка, которую нельзя нажать."
        ),
    )
    d.kicker("03  /  РЕШЕНИЕ")
    d.headline("Проверяем сайт как клиент.", size=36)
    d.text(
        "Клики, формы, заявки, консоль и мобильная вёрстка — в реальном браузере.",
        (M, 118, 832, 20),
        13.5,
        MUTED,
        line=1.2,
    )

    d.text(
        "Реальный отчёт с демо-стенда",
        (M, 154, 520, 14),
        10.5,
        LABEL,
        font="sans",
        line=1.0,
    )
    d.card((M - 4, 170, 528, 232), fill=WHITE, line_color=LINE, radius=0.04, shadow=True)
    d.add(
        "insert.picture",
        {"path": str(IMG / "report-findings.png"), "rect": [M, 174, 520, 224]},
    )

    d.card((608, 170, 288, 232), fill=ACCENT_SOFT, line_color=ACCENT_SOFT, radius=0.08, shadow=False)
    d.text("30–60", (628, 186, 248, 48), 42, ACCENT, True, font="sans", line=1.0)
    d.text("секунд до первого отчёта", (628, 232, 248, 18), 11.5, INK, True, line=1.1)
    d.rule(628, 258, 248, ACCENT, 0.75)
    for i, (num, title) in enumerate(
        [
            ("01", "Обходим страницы"),
            ("02", "Проверяем клики и формы"),
            ("03", "Показываем 3 действия"),
        ]
    ):
        yy = 268 + i * 38
        d.text(num, (628, yy + 1, 22, 14), 9.5, ACCENT, True, font="mono", line=1.0)
        d.text(title, (654, yy, 224, 18), 12.5, INK, line=1.0)
    d.text("без установки и плагинов", (628, 382, 248, 14), 9.5, MUTED, line=1.0)

    d.card((M, 420, 832, 50), fill=SAND, line_color=SAND, radius=0.08, shadow=False)
    d.text(
        "Не «доступность 74%», а кнопка, которую нельзя нажать.",
        (M + 20, 436, 792, 20),
        15,
        INK,
        True,
        line=1.0,
    )
    d.footer()

    # ------------------------------------------------------------ 4. подтверждение
    light(
        d,
        notes=(
            "Опрос 09–16.11.2026, 69 ответов. 74% (48 из 65) ловили неработающий "
            "объект. 70% (28 из 40) готовы платить, но почти все — «если цена "
            "адекватна»; 23 из 24 назвали ≤ $23/мес, Starter $19 в вилке. 43 из 65 — "
            "за автопроверку после релиза. 29 email — пул пилота. Честно: выборка "
            "смещена, 84% студенты; второй круг с владельцами — в декабре. Не "
            "выдавать это за подтверждение рынка."
        ),
    )
    d.kicker("04  /  ЧТО ПОДТВЕРДИЛ ОПРОС")
    d.headline("Боль частая. Цена — в рынке.", size=38)
    d.text(
        "Опрос 69 человек  ·  09–16.11.2026  ·  84% студенты — второй круг с владельцами в декабре.",
        (M, 122, 832, 18),
        12.5,
        MUTED,
        line=1.1,
    )
    stat(
        d,
        "74%",
        "сталкивались с неработающим объектом",
        M,
        180,
        260,
        size=68,
        label_size=13,
    )
    d.text("48 из 65", (M, 302, 260, 16), 10.5, LABEL, line=1.0)
    stat(
        d,
        "70%",
        "готовы платить, если цена адекватна",
        356,
        180,
        250,
        size=68,
        color=CORAL,
        label_size=13,
    )
    d.text("28 из 40", (356, 302, 250, 16), 10.5, LABEL, line=1.0)

    d.card((660, 184, 236, 190), fill=SAND, line_color=SAND, radius=0.06, shadow=False)
    d.label("ЧТО ЕЩЁ", 680, 200, 196)
    d.text("43 из 65", (680, 224, 196, 22), 16, ACCENT, True, font="sans", line=1.0)
    d.text("за автопроверку после релиза", (680, 246, 196, 32), 10.5, MUTED, line=1.2)
    d.text("23 из 24", (680, 276, 196, 22), 16, ACCENT, True, font="sans", line=1.0)
    d.text("назвали цену ≤ $23/мес", (680, 298, 196, 30), 10.5, MUTED, line=1.2)
    d.text("29 email", (680, 332, 196, 22), 16, ACCENT, True, font="sans", line=1.0)
    d.text("пул для пилота", (680, 354, 196, 16), 10.5, MUTED, line=1.0)

    d.rule(M, 388, 832, LINE, 0.75)
    d.text(
        "Дальше — 20 интервью с владельцами, не студентами.",
        (M, 402, 832, 28),
        18,
        ACCENT,
        True,
        line=1.1,
    )
    d.text(
        "Сейчас это сигнал, а не подтверждение рынка.",
        (M, 434, 832, 18),
        11,
        LABEL,
        line=1.1,
    )
    d.footer()

    # ------------------------------------------------------------ 5. ЦА
    light(
        d,
        notes=(
            "Целевая аудитория — владелец малого бизнеса или ИП без технической "
            "команды. Сайт на Tilda, WordPress или конструкторе, часто его делал "
            "фрилансер. Платят из личных денег; подписка $19–59/мес или пакет. "
            "Задача — заявки с сайта и понимание, что сломалось, до жалобы клиента. "
            "250 тыс. сайтов с заявками — наш SAM."
        ),
    )
    d.kicker("05  /  КОМУ")
    d.headline("Владелец сайта без техкоманды.", size=34)
    d.text(
        "Малый бизнес и ИП. Сайт на Tilda или WordPress, часто сделан фрилансером.",
        (M, 120, 832, 18),
        13.5,
        MUTED,
        line=1.1,
    )
    rows = [
        ("Кто", "малый бизнес и ИП, 25–45 лет"),
        ("Сайт", "лендинг, магазин, визитка на Tilda / WordPress"),
        ("Команда", "разработчика нет — сайт делал фрилансер"),
        ("Деньги", "платит из личных; подписка $19–59/мес или пакет"),
        ("Задача", "заявки с сайта; узнать о поломке до клиента"),
    ]
    y = 160
    for tag, body in rows:
        d.rule(M, y, 470, LINE, 0.75)
        d.text(tag, (M, y + 10, 110, 20), 13, ACCENT, True, line=1.0)
        d.text(body, (M + 130, y + 12, 340, 22), 12.5, INK, line=1.15)
        y += 48

    d.card((560, 160, 336, 220), fill=DARK_BG, line_color=DARK_BG, radius=0.06, shadow=False)
    d.label("ТИПИЧНАЯ ФОРМУЛИРОВКА", 580, 178, 296, ACCENT_DARK)
    d.text(
        "«Сайт вроде работает.\nНо заявок нет —\nи я не знаю почему».",
        (580, 208, 296, 110),
        18,
        WHITE,
        True,
        line=1.3,
    )
    d.text(
        "— владелец сайта, из интервью",
        (580, 336, 296, 18),
        10,
        DARK_MUTED,
        font="sans",
        line=1.0,
    )

    d.text("250 000", (M, 418, 220, 36), 30, ACCENT, True, font="sans", line=1.0)
    d.text(
        "сайтов с заявками — наш SAM",
        (M + 150, 426, 400, 20),
        13,
        INK,
        True,
        line=1.0,
    )
    d.text(
        "оценка, Inclient 2026",
        (M + 150, 448, 300, 16),
        10.5,
        LABEL,
        line=1.0,
    )
    d.footer()

    # ------------------------------------------------------------ 6. конкуренты
    light(
        d,
        notes=(
            "Сравнение по задачам, а не по количеству правил. Lighthouse — разовые "
            "метрики, не проверяет клики и формы. UptimeRobot видит только "
            "доступность сервера. Ручной аудит глубокий, но дорогой и редкий; дифф и "
            "ТЗ делает частично. webscope проверяет клики, формы и заявки регулярно, "
            "показывает дифф и отдаёт готовое ТЗ. Границы: 2FA, капчи и сложный JS "
            "покрыты не полностью."
        ),
    )
    d.kicker("06  /  КОНКУРЕНТЫ")
    d.headline("Клики и формы — после каждого релиза.", size=30)
    d.text(
        "Сравнение по задачам, а не по количеству правил.",
        (M, 116, 600, 18),
        13,
        MUTED,
        line=1.1,
    )
    d.text(
        "✓ есть   ~ частично   ✗ нет",
        (M + 600, 118, 232, 14),
        10,
        LABEL,
        align="right",
        font="sans",
        line=1.0,
    )

    x0, y0 = M, 150
    label_w = 248.0
    col_w = (832 - label_w) / 4
    d.box((x0, y0, 832, 36), INK)
    d.box((x0 + label_w + col_w * 3, y0, col_w, 36), ACCENT)
    heads = ["", "Lighthouse", "UptimeRobot", "Ручной аудит", "webscope"]
    for i, name in enumerate(heads):
        if not name:
            continue
        cx = x0 + label_w + col_w * (i - 1)
        d.text(
            name,
            (cx, y0 + 11, col_w, 18),
            11.5,
            WHITE,
            i == 4,
            align="center",
            line=1.0,
        )

    d.box((x0 + label_w + col_w * 3, y0 + 36, col_w, 6 * 42), ACCENT_SOFT)
    cells = [
        ("Клики и CTA", "✗", "✗", "✓", "✓"),
        ("Формы и заявки", "✗", "✗", "✓", "✓"),
        ("Дифф после релиза", "✗", "✗", "~", "✓"),
        ("Готовое ТЗ", "✗", "✗", "~", "✓"),
        ("Регулярно, без запроса", "✗", "✓", "✗", "✓"),
        ("2FA и капчи", "✗", "✗", "✓", "✗"),
    ]
    y = y0 + 36
    for row in cells:
        d.text(row[0], (x0 + 12, y + 12, label_w - 16, 20), 12.5, INK, True, line=1.0)
        for i in range(1, 5):
            mark = row[i]
            color = OK if mark == "✓" else (MODERATE if mark == "~" else MINOR)
            cx = x0 + label_w + col_w * (i - 1)
            d.text(mark, (cx, y + 7, col_w, 26), 14, color, True, align="center", line=1.0)
        d.rule(x0, y + 42, 832, LINE_SOFT, 0.75)
        y += 42

    d.text(
        "Lighthouse — разовый снимок. Мы — наблюдение после каждого релиза.",
        (M, 456, 832, 20),
        13,
        ACCENT,
        True,
        line=1.0,
    )
    d.footer()

    # ------------------------------------------------------------ 7. УТП
    light(
        d,
        notes=(
            "УТП: не соревнуемся в отчётах, соревнуемся в непрерывности. Отчёт "
            "устаревает на следующий день, наблюдение — нет. Детерминированный "
            "движок без LLM в ядре; каждая находка подтверждена в браузере. Дифф "
            "показывает, что сломалось после релиза. Готовое ТЗ можно отдать "
            "разработчику или AI-агенту. FP < 10% — цель пилота, не обещание."
        ),
    )
    d.kicker("07  /  ПОЧЕМУ МЫ")
    d.headline("Наблюдение, а не аудит.", size=38)
    d.text(
        "Отчёт устаревает на следующий день. Дифф — нет.",
        (M, 120, 832, 18),
        13.5,
        MUTED,
        line=1.1,
    )
    d.text(
        "Так выглядит находка: селектор, причина и что сделать",
        (M, 158, 832, 14),
        10.5,
        LABEL,
        font="sans",
        line=1.0,
    )
    d.card((M - 4, 174, 840, 285), fill=WHITE, line_color=LINE, radius=0.04, shadow=True)
    d.add(
        "insert.picture",
        {"path": str(IMG / "finding-blocker.png"), "rect": [M, 178, 832, 277]},
    )
    d.text(
        "До клиента  ·  дифф после релиза  ·  готовое ТЗ разработчику",
        (M, 470, 832, 16),
        12.5,
        ACCENT,
        True,
        line=1.0,
    )
    d.footer()

    # ------------------------------------------------------------ 8. рынок
    light(
        d,
        notes=(
            "Рынок считаем снизу вверх, в деньгах. 1,2 млн сайтов на WordPress и "
            "Tilda в РФ — TAM $274 млн/год (оценка Inclient 2026). 250 тыс. "
            "принимают заявки — SAM $57 млн/год. 80 платящих клиентов — это 0,03% "
            "SAM и $18 тыс. ARR; сценарий, не прогноз. Старт — Беларусь, оплата "
            "Рынок считаем снизу вверх, а не «сколько сайтов в мире»: 157 430 "
            "доменов в Байнете (beCloud, июль 2026), из них около четверти — "
            "коммерческие сайты с заявкой, это ~39 тыс. При чеке 62 BYN это ~$8,8 млн "
            "в год. 80 клиентов = 0,2% — это проверяемо на пилоте. .ru в семь раз "
            "больше, но требует РФ-юрлица и эквайринга: это второй шаг."
        ),
    )
    d.kicker("08  /  РЫНОК")
    d.headline("80 клиентов — это 0,2% рынка, а не 0,03%.", size=34)
    d.text(
        "Считаем снизу вверх: сайты → чек → доля. Не «1,2 млн сайтов и $274 млн».",
        (M, 120, 832, 18),
        13,
        MUTED,
        line=1.1,
    )

    ladder = [
        ("TAM", "~315 тыс. сайтов", 520.0, "~$70 млн/год",
         "Байнет + .ru — потолок, а не рынок"),
        ("SAM", "39 тыс. сайтов", 64.0, "~$8,8 млн/год",
         "Беларусь: сайты с формой заявки — наша оценка"),
        ("SOM", "80 клиентов", 4.0, "$18 тыс. ARR", "0,2% SAM — сценарий"),
    ]
    y = 170
    for tag, label, bar_w, value, note in ladder:
        d.text(tag, (M, y, 60, 16), 10.5, ACCENT, True, font="mono", line=1.0)
        d.text(label, (M + 70, y - 2, 280, 18), 13, INK, True, line=1.0)
        d.rule(M + 70, y + 24, 520, LINE_SOFT, 8)
        if tag == "SOM":
            d.box((M + 70, y + 14, 4, 24), CORAL)
        else:
            d.rule(M + 70, y + 24, bar_w, ACCENT, 8)
        d.text(
            value,
            (M + 610, y - 2, 222, 18),
            14,
            INK,
            True,
            align="right",
            font="sans",
            line=1.0,
        )
        d.text(note, (M + 70, y + 38, 520, 14), 10.5, MUTED, line=1.0)
        if tag == "SOM":
            d.text("0,2%", (M + 82, y + 18, 80, 14), 10.5, CORAL, True, line=1.0)
        y += 74

    d.text(
        "80 клиентов × $19 × 12 = $18 тыс. ARR",
        (M, 396, 832, 24),
        18,
        INK,
        True,
        line=1.0,
    )
    d.text(
        "80 клиентов — это 0,2% доступного рынка Беларуси.",
        (M, 424, 832, 18),
        12.5,
        ACCENT,
        True,
        line=1.0,
    )
    d.text(
        "Домены: beCloud, 07.2026 — 157 430 .by+.бел. CMS: W3Techs, 08.2026. "
        "Доля сайтов с заявкой и чек — наши допущения, проверяем на пилоте.",
        (M, 470, 832, 26),
        10.5,
        LABEL,
        line=1.15,
    )
    d.footer()

    # ------------------------------------------------------------ 9. экономика
    light(
        d,
        notes=(
            "Экономику считаем по ставкам Беларуси 2026, а не «примерно»: эквайринг "
            "bePaid 2,4% по картам, НПД 10% — остаётся $16,69. Постоянные $60 в месяц "
            "(хостинг, LLM-API, домен), значит безубыточность на четырёх клиентах. "
            "Если переходить на ИП — УСН 6% плюс ФСЗН не ниже 300,30 BYN в месяц, "
            "это ~$92, и безубыточность уезжает к десяти клиентам. Поэтому режим "
            "выбираем с бухгалтером: НПД дешевле, но SaaS-доступ под НПД — серая зона."
        ),
    )
    d.kicker("09  /  ЭКОНОМИКА")
    d.headline("MVP готов. $800 — на запуск.", size=34)
    d.text(
        "4 недели — подключить биллинг и выйти на пилоты.",
        (M, 120, 832, 18),
        13.5,
        MUTED,
        line=1.1,
    )

    d.card((M, 160, 500, 250), fill=WHITE, line_color=LINE, radius=0.06, shadow=True)
    d.label("ОДНА ПОДПИСКА", M + 24, 176, 300)
    d.text("$19/мес", (M + 24, 198, 300, 44), 36, ACCENT, True, font="sans", line=1.0)
    d.text(
        "−2,4% эквайринг (bePaid)  ·  −10% НПД",
        (M + 24, 246, 452, 18),
        11,
        MUTED,
        line=1.0,
    )
    d.rule(M + 24, 274, 452, LINE, 0.75)
    d.text(
        "$16,69 — остаётся с клиента",
        (M + 24, 288, 452, 24),
        16,
        INK,
        True,
        line=1.0,
    )
    d.text(
        "4 клиента × $16,69 = $66,8",
        (M + 24, 316, 452, 24),
        16,
        INK,
        True,
        line=1.0,
    )
    d.text("− $60 постоянных = в плюсе", (M + 24, 348, 452, 24), 16, ACCENT, True,
           line=1.0)
    d.text(
        "Безубыточность — 4 клиента, а не 10.",
        (M + 24, 378, 452, 16),
        10.5,
        MUTED,
        line=1.0,
    )

    d.card((600, 160, 296, 250), fill=DARK_BG, line_color=DARK_BG, radius=0.06, shadow=False)
    d.label("STARTER  ·  $19/мес", 620, 176, 256, ACCENT_DARK)
    d.text("200 находок · 5 сайтов", (620, 208, 256, 18), 14, WHITE, True, line=1.0)
    d.text("Watchdog · диффы · история", (620, 236, 256, 18), 12, DARK_BODY, line=1.0)
    d.text("Отчёт в браузере, без установки", (620, 262, 256, 18), 12, DARK_BODY, line=1.0)
    d.text("Готовое ТЗ разработчику", (620, 288, 256, 18), 12, DARK_BODY, line=1.0)
    d.rule(620, 320, 256, DARK_LINE, 0.75)
    d.text("Пакет $29 · 10 проверок", (620, 334, 256, 18), 13, ACCENT_DARK, True, line=1.0)
    d.text("вход, не основа модели", (620, 356, 256, 16), 10.5, DARK_MUTED, line=1.0)

    d.text(
        "Постоянные $60: хостинг $25 · LLM-API $25 · домен и почта $10",
        (M, 430, 832, 18),
        11,
        MUTED,
        line=1.0,
    )
    d.text(
        "Если ИП, а не НПД: УСН 6% + ФСЗН 300,30 BYN/мес (~$92) → безубыточность ~10 клиентов",
        (M, 452, 832, 18),
        10.5,
        LABEL,
        line=1.0,
    )
    d.text(
        "LTV ~$134 (8 мес × $16,69) · CAC — гипотеза $30 · НПД для SaaS-доступа — серая зона: "
        "поэтому в ask бухгалтер",
        (M, 474, 832, 26),
        10.5,
        LABEL,
        line=1.15,
    )
    d.footer()

    # ------------------------------------------------------------ 10. статус и план
    light(
        d,
        notes=(
            "Статус честный: MVP, 8 модулей, 364 теста, демо работает — это уже "
            "сделано. Сейчас: биллинг и лимиты, оферта и налоги, Free = 5. Через 6 "
            "недель: 29 контактов → 10 платящих пилотов, Watchdog-вебхуки, retention. "
            "Дальше: роли и изоляция, API и агентства, EAA-отчёт. Ask: $800 на "
            "запуск, 10–20 сайтов на пилот, интро к бухгалтеру."
        ),
    )
    d.kicker("10  /  СТАТУС И ПЛАН")
    d.headline("Сделано → сейчас → пилот.", size=34)
    d.text(
        "Честный порядок: что уже работает и что нужно, чтобы дойти до платежей.",
        (M, 120, 832, 18),
        13,
        MUTED,
        line=1.1,
    )

    phases = [
        ("СДЕЛАНО", "MVP · 8 модулей\n364 теста · CI\nдемо работает", "done"),
        ("СЕЙЧАС", "биллинг и лимиты\nоферта и налоги\nFree = 5", "now"),
        ("6 НЕДЕЛЬ", "29 контактов → 10 пилотов\nWatchdog: вебхуки\nretention", "next"),
        ("2027", "роли и изоляция\nAPI и агентства\nEAA-отчёт", "future"),
    ]
    n = len(phases)
    col_w = (832 - (n - 1) * 14) / n
    rail_y = 190
    d.rule(M, rail_y, 832, LINE, 2)
    progress_w = col_w + 14 + col_w / 2
    d.rule(M, rail_y, progress_w, ACCENT, 3)

    x = M
    for i, (phase_label, body, state) in enumerate(phases):
        cx = x + col_w / 2
        d.rule(cx, rail_y - 8, 1, LINE_SOFT, 0.75)
        if state == "done":
            d.card((cx - 10, rail_y - 10, 20, 20), fill=ACCENT, line_color=ACCENT, radius=0.5, shadow=False)
            d.text("✓", (cx - 10, rail_y - 10, 20, 20), 10, WHITE, True, align="center", anchor="middle", line=1.0)
        elif state == "now":
            d.card((cx - 10, rail_y - 10, 20, 20), fill=CORAL, line_color=CORAL, radius=0.5, shadow=False)
            d.text(f"{i + 1:02d}", (cx - 10, rail_y - 10, 20, 20), 9, WHITE, True, align="center", anchor="middle", font="mono", line=1.0)
        else:
            d.card((cx - 10, rail_y - 10, 20, 20), fill=SOFT, line_color=LINE, radius=0.5, shadow=False)
            d.text(f"{i + 1:02d}", (cx - 10, rail_y - 10, 20, 20), 9, LABEL, True, align="center", anchor="middle", font="mono", line=1.0)

        top = rail_y + 18
        d.card((x, top, col_w, 150), fill=PAPER, line_color=CORAL if state == "now" else LINE, radius=0.06, shadow=False)
        d.label(phase_label, x + 12, top + 12, col_w - 24, CORAL if state == "now" else (ACCENT if state == "done" else LABEL))
        d.text(body, (x + 12, top + 34, col_w - 24, 120), 11.5, INK, line=1.4)
        if state == "now":
            d.text("вы здесь", (x + 12, top + 126, col_w - 24, 14), 9.5, CORAL, True, line=1.0)
        x += col_w + 14

    d.card((M, 390, 832, 44), fill=DARK_BG, line_color=DARK_BG, radius=0.06, shadow=False)
    d.text(
        "ASK  ·  $800 на запуск  ·  10–20 сайтов на пилот  ·  интро к бухгалтеру",
        (M + 20, 404, 792, 20),
        13,
        WHITE,
        True,
        line=1.0,
    )
    d.text(
        "Сроки — ориентир; налоги и НДС — с бухгалтером.",
        (M, 452, 832, 16),
        10.5,
        LABEL,
        line=1.0,
    )
    d.footer()

    # ------------------------------------------------------------ 11. команда
    light(
        d,
        notes=(
            "Команда: Владислав Мещеряк, основатель и разработчик. Сам делает "
            "продукт, бэкенд, QA и инфраструктуру. Почему один — преимущество: "
            "низкий burn, скорость решений, автоматизация вместо ручного QA. "
            "Доказательства: 8 модулей, 364 теста, 29 контактов. Контакты: Telegram, "
            "почта, GitHub. Пилот — 10–20 сайтов."
        ),
    )
    d.kicker("11  /  КОМАНДА")
    d.headline("Один основатель.\nПродукт уже работает.", size=34)
    d.text(
        "Сам пишу код, проверяю и говорю с клиентами.",
        (M, 158, 832, 18),
        13.5,
        MUTED,
        line=1.1,
    )

    d.card((M, 186, 120, 120), fill=ACCENT, line_color=ACCENT, radius=0.5, shadow=False)
    d.text("ВМ", (M, 186, 120, 120), 36, WHITE, True, align="center", anchor="middle", line=1.0)
    d.text("Владислав Мещеряк", (M + 144, 192, 360, 28), 24, INK, True, line=1.0)
    d.text("Основатель и разработчик", (M + 144, 224, 360, 20), 13, MUTED, line=1.0)

    facts = [("8", "модулей"), ("364", "теста"), ("29", "контактов")]
    x = M + 144
    for value, label in facts:
        d.text(value, (x, 264, 90, 30), 22, ACCENT, True, font="sans", line=1.0)
        d.text(label, (x, 294, 100, 16), 10.5, MUTED, line=1.0)
        x += 110

    d.card((520, 186, 376, 200), fill=SAND, line_color=SAND, radius=0.06, shadow=False)
    d.label("ПОЧЕМУ ОДИН — ПРЕИМУЩЕСТВО", 540, 202, 336)
    bullets = [
        ("низкий burn", "без зарплат и лишних ролей"),
        ("быстрее решения", "без согласований"),
        ("автоматизация", "вместо ручного QA"),
    ]
    y = 224
    for title, body in bullets:
        d.text(title, (540, y, 336, 18), 13, INK, True, line=1.0)
        d.text(body, (540, y + 18, 336, 16), 10.5, MUTED, line=1.0)
        y += 46

    d.card((M, 404, 832, 64), fill=PAPER, line_color=LINE, radius=0.04, shadow=False)
    contacts = [
        ("TELEGRAM", "@WhatMeIsLove"),
        ("ПОЧТА", "celerval5@gmail.com"),
        ("GITHUB", "github.com/xDefox/qa-startup"),
    ]
    x = M + 20
    for name, value in contacts:
        d.label(name, x, 414, 250)
        d.text(value, (x, 432, 260, 20), 11.5, INK, True, line=1.0, font="mono")
        x += 270
    d.text(
        "Демо и код — по запросу  ·  пилот: 10–20 сайтов",
        (M, 480, 832, 16),
        10.5,
        LABEL,
        line=1.0,
    )
    d.footer()

    # ------------------------------------------------------------ 12. финал
    dark(
        d,
        notes=(
            "Финал: благодарность, просьба о пилоте и контакты. Закончить "
            "просьбой, а не повторением названия. Контакты заполнены."
        ),
    )
    d.kicker("ФИНАЛ", dark=True)
    d.headline("Дайте 10 сайтов.\nВернусь с цифрами.", size=40, color=WHITE, y=120)
    d.text(
        "6 недель  ·  10 пилотов  ·  отчёт с динамикой до/после.",
        (M, 268, 832, 20),
        15,
        DARK_BODY,
        line=1.0,
    )
    d.card((M, 324, 832, 58), fill=ACCENT, line_color=ACCENT, radius=0.06, shadow=False)
    d.text(
        "Что нужно: 10–20 сайтов на пилот  ·  $800 на запуск  ·  интро к бухгалтеру.",
        (M + 20, 340, 792, 28),
        14,
        WHITE,
        True,
        line=1.1,
    )
    d.text(
        "celerval5@gmail.com  ·  @WhatMeIsLove  ·  qa-startup.onrender.com",
        (M, 414, 832, 18),
        11,
        DARK_MUTED,
        line=1.0,
        font="mono",
    )
    d.text(
        "Сайт ломается тихо. Давайте слышать это первыми.",
        (M, 444, 832, 18),
        12.5,
        ACCENT_DARK,
        line=1.0,
    )
    page_no(d, dark_theme=True)


    # ------------------------------------------------------------ Q&A (скрытые)
    _appendix(d)
    return d


def _appendix(d: bd.Deck) -> None:
    """Скрытые слайды для вопросов: открывать только под тему."""
    # A1. Почему 5 находок
    light(
        d,
        notes=(
            "Почему 5: средний сайт даёт 12–18 находок за полный скан. 5 — это "
            "30–40%, достаточно увидеть критичное и оценить инструмент, но мало, "
            "чтобы починить весь продакшн. Апсейл — на шестой находке. Free=5 — модель; "
            "лимит подключаем (roadmap). Защита от абьюза сейчас: регистрация/email "
            "+ rate-limit; device fingerprint + Stripe-check + A/B 5vs10 — в работе."
        ),
    )
    d.kicker("Q&A  /  ПОЧЕМУ 5 НАХОДОК")
    d.headline("5 находок — это 30–40% отчёта.", size=30)
    qa1 = [
        ("12–18", "находок даёт средний сайт за полный скан"),
        ("5", "≈ 30–40% отчёта: видно ценность, не видно всего"),
        ("6-я", "находка — естественный момент апсейла"),
    ]
    y = 170
    for value, body in qa1:
        d.text(value, (M, y, 160, 30), 22, ACCENT, True, font="mono", line=1.0)
        d.text(body, (M + 180, y + 4, 620, 24), 12, INK, line=1.3)
        d.rule(M, y + 44, 832, LINE_SOFT, 0.75)
        y += 58
    d.text(
        "Абьюз: регистрация/email + rate-limit сейчас; device fingerprint + Stripe-check + A/B 5 vs 10 — roadmap.",
        (M, 380, 832, 20),
        10.5,
        MUTED,
        line=1.3,
    )
    qa_footer(d)
    d.add("slide.hide", {"index": d.slide, "hidden": True})

    # A2. Откуда цифры экономики
    light(
        d,
        notes=(
            "Каждая цифра имеет основание: цена подписки — тариф; маржа — инфраструктура "
            "(LLM не используется; статья LLM — резерв) дешевле 15 центов на сайт в "
            "месяц; постоянные — консервативные; безубыточность — арифметика до "
            "налогов; CAC — тест трафика; LTV — 8 месяцев удержания; сценарий — 80 "
            "подписок по 19 долларов. Пакет проверок: 10 за 29 долларов, это около "
            "2,90 за проверку; 50 за 99, 100 за 179. Цена пакета — гипотеза: в опросе "
            "спрашивали только про месячную подписку. Цены в долларах, оплата BYN + "
            "USD; налоговый режим, НДС, контрагенты — проверка с бухгалтером. Всё "
            "гипотезы, не прогноз."
        ),
    )
    d.kicker("Q&A  /  ОТКУДА ЦИФРЫ")
    d.headline("У каждой цифры — основание.", size=30)
    qa2 = [
        ("Starter $19/мес", "тариф: 200 находок, 5 сайтов"),
        ("Пакет $29/10", "≈ $2,90 за проверку; 50 — $99, 100 — $179 — гипотеза"),
        ("Маржа ~85% до налогов", "acquiring ~3% + инфра < $0,15 + резерв; после налогов — ниже"),
        ("~$150/мес", "консервативные постоянные; без LLM"),
        ("≈10 клиентов", "150 / (19 × 0,85) = 9,3; до налогов; реальный BEP выше"),
        ("CAC ~$30", "$250 тест трафика / 8 платящих из пилота"),
        ("LTV ~$128", "8 месяцев удержания × $16 net = $128"),
        ("80 → MRR $1 520", "80 × $19; выручка 2027 ≈ $9 тыс. с рампой"),
    ]
    y = 158
    for value, basis in qa2:
        d.text(value, (M, y, 220, 20), 11, INK, True, font="mono", line=1.1)
        d.text(basis, (M + 236, y, 596, 20), 9.5, MUTED, line=1.2)
        d.rule(M, y + 22, 832, LINE_SOFT, 0.75)
        y += 32
    d.text(
        "Все цифры — гипотезы; проверяем на живом трафике. Сценарий — не прогноз. Цены/маржа/BEP — до налогов.",
        (M, 448, 832, 18),
        9.5,
        LABEL,
        line=1.2,
    )
    qa_footer(d)
    d.add("slide.hide", {"index": d.slide, "hidden": True})

    # A3. Безопасность
    light(
        d,
        notes=(
            "SSRF: только http/https, приватные адреса блокируются. Креды скоупятся "
            "origin'ом сайта: чужой хост не получает ни Authorization, ни Cookie. "
            "robots.txt уважается. Пароли сайтов храним локально и только для входа "
            "при проверке. Веб-вход — регистрация + сессии (scrypt, CSRF); ролей нет. "
            "Сайты сейчас публичны между аккаунтами (commit 183c9d4); изоляция — "
            "roadmap. Перед публичным SaaS: биллинг, лимиты, изоляция сайтов/браузера."
        ),
    )
    d.kicker("Q&A  /  БЕЗОПАСНОСТЬ")
    d.headline("Секреты не уходят чужим хостам.", size=28)
    qa4 = [
        ("SSRF", "только http/https; private IP и credentials блокируются"),
        ("Креды", "Authorization и Cookie — только хостам сайта (credscope)"),
        ("robots.txt", "уважается по умолчанию"),
        ("Пароли", "сайтов: локально + Fernet; вход: scrypt + сессии"),
        ("Веб-вход", "регистрация + сессии, CSRF; ролей нет"),
    ]
    y = 160
    for name, body in qa4:
        d.text(name, (M, y, 150, 20), 11, ACCENT, True, line=1.1)
        d.text(body, (M + 166, y, 666, 20), 10, INK, line=1.25)
        d.rule(M, y + 26, 832, LINE_SOFT, 0.75)
        y += 40
    d.text(
        "Перед публичным SaaS: биллинг, лимиты, изоляция сайтов/браузера. Сейчас сайты публичны между аккаунтами.",
        (M, 386, 832, 20),
        10.5,
        MUTED,
        line=1.3,
    )
    qa_footer(d)
    d.add("slide.hide", {"index": d.slide, "hidden": True})

    # A4. Watchdog
    light(
        d,
        notes=(
            "Watchdog — не аддон, а нормальный режим работы. Что работает сейчас: "
            "периодические проверки (daily/weekly/monthly), дифф, алерты "
            "email/Telegram по новым/ухудшившимся, восстановление, защита от "
            "зависших прогонов; недельный скан — фоллбэк. Что в разработке "
            "(roadmap): CI/CD-вебхуки (GitHub, GitLab, Vercel, Netlify, Cloudflare), "
            "инкрементальный скан + сохранение снапшотов; алерт за 5 минут не "
            "гарантируем. Не говорить, что webhook-режим готов; «на время пакета» не "
            "реализовано."
        ),
    )
    d.kicker("Q&A  /  WATCHDOG")
    d.headline("Watchdog: проверки + алерты; webhook — в работе.", size=24)
    qa5 = [
        ("Работает", "расписание daily/weekly/monthly + дифф + алерты email/TG + восстановление"),
        ("Надёжность", "защита от зависших прогонов; сброс при старте"),
        ("В работе", "CI/CD-webhook + инкрементальный скан + снапшоты (roadmap)"),
        ("Где webhook", "GitHub · GitLab · Vercel · Netlify · Cloudflare (в разработке)"),
        ("Статус", "расписание + алерты — да; алерт за 5 мин / на время пакета — нет"),
    ]
    y = 160
    for name, body in qa5:
        d.text(name, (M, y, 150, 20), 11, ACCENT, True, line=1.1)
        d.text(body, (M + 166, y, 666, 20), 10, INK, line=1.25)
        d.rule(M, y + 26, 832, LINE_SOFT, 0.75)
        y += 40
    d.text(
        "Почему в Starter: удержание. Клиент видит ценность в момент боли → LTV выше (гипотеза, измеряем).",
        (M, 386, 832, 20),
        10.5,
        MUTED,
        line=1.3,
    )
    qa_footer(d)
    d.add("slide.hide", {"index": d.slide, "hidden": True})

    # A5. Подписка или пакет проверок
    light(
        d,
        notes=(
            "Два способа платить. Подписка Starter 19 долларов в месяц — основа: 200 "
            "находок, 5 сайтов, Watchdog, диффы и история; для живого сайта, где нужен "
            "контроль после каждого релиза. Пакет проверок — вход для разовых задач: "
            "10 проверок 29 долларов, 50 — 99, 100 — 179; без подписки, сканы не "
            "сгорают; для запуска, редизайна, сезонных проектов. Пакет — вход, подписка "
            "— основа: разовая проверка приводит к регулярному контролю. 6 пакетов или "
            "10 подписок покрывают постоянные ~150 долларов в месяц (до налогов). Цену "
            "пакета в опросе не измеряли — гипотеза. Реальность: пакеты покупаемы "
            "через API + Stripe/ЮKassa (нужны ключи; баги починить); подписка-checkout "
            "подключается; лимиты энфорсятся; BYN + USD; цены до налогов."
        ),
    )
    d.kicker("Q&A  /  ПОДПИСКА ИЛИ ПАКЕТ")
    d.headline("Два способа платить.", size=30)
    d.card((M, 170, 400, 210), fill=DARK_BG, line_color=DARK_LINE, radius=0.08)
    d.label("ПОДПИСКА — ОСНОВА", M + 20, 186, 360, RED_ON_DARK)
    d.text("$19/мес", (M + 20, 212, 360, 38), 26, WHITE, True, font="mono", line=1.0)
    d.text(
        "200 находок · 5 сайтов\nWatchdog (расписание + алерты) · диффы · история\n"
        "Для живого сайта: контроль после релиза (webhook — в работе)",
        (M + 20, 260, 360, 110),
        11,
        DARK_BODY,
        line=1.4,
    )
    d.card((M + 432, 170, 400, 210), fill=PAPER, line_color=LINE, radius=0.08)
    d.label("ПАКЕТ ПРОВЕРОК — ВХОД", M + 452, 186, 360, ACCENT)
    d.text(
        "$29 / 10 проверок",
        (M + 452, 212, 360, 38),
        22,
        INK,
        True,
        font="mono",
        line=1.0,
    )
    d.text(
        "Без подписки, сканы не сгорают\n50 — $99 · 100 — $179\n"
        "Для запуска, редизайна, сезонных проектов",
        (M + 452, 260, 360, 110),
        11,
        MUTED,
        line=1.4,
    )
    d.text(
        "Пакет — вход, подписка — основа: разовая проверка приводит к регулярному контролю.",
        (M, 398, 832, 20),
        11,
        INK,
        True,
        line=1.2,
    )
    d.text(
        "6 пакетов или 10 подписок покрывают ~$150/мес (до налогов). Цену пакета не измеряли — гипотеза. BYN + USD.",
        (M, 424, 832, 20),
        9.5,
        LABEL,
        line=1.2,
    )
    qa_footer(d)
    d.add("slide.hide", {"index": d.slide, "hidden": True})


def main() -> int:
    deck = build()
    if not CLI.exists():
        print(f"нет deckcraft-cli: {CLI}", file=sys.stderr)
        return 1
    args = [str(CLI), "run"]
    for cmd in deck.cmds:
        args += ["--cmd", cmd]
    args += ["--save", str(OUT.with_suffix(".deckcraft"))]
    result = subprocess.run(args, capture_output=True, text=True, check=False)
    if result.returncode != 0:
        print(result.stdout[-3000:])
        print(result.stderr[-3000:], file=sys.stderr)
        return result.returncode
    failures = [ln for ln in result.stdout.splitlines() if ln.startswith("deckcraft-cli:")]
    print(f"команд: {len(deck.cmds)}, слайдов: {deck.page}")
    for warn in deck.warnings:
        print("  !", warn)
    for line in failures:
        print("  ✗", line)
    for fmt in ("pptx", "pdf"):
        target = OUT.with_suffix(f".{fmt}")
        args = [str(CLI), "convert", str(OUT.with_suffix(".deckcraft")), str(target)]
        subprocess.run(args, capture_output=True, text=True, check=False)
        print(f"{fmt}: {'ok' if target.exists() else 'FAIL'}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
