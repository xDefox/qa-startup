"""Демо-наполнение базы: аккаунт, сайты и история проверок.

Зачем это нужно. SQLite-файл живёт на постоянном диске (volume), а не в образе
контейнера. При деплое без volume контейнер стартует с пустой файловой
системой — и вместе с ней пропадают аккаунт и история проверок. Чтобы стенд
не выглядел «пустым» после каждого переезда, демо-данные можно создать
идемпотентно при старте приложения (``WEBSCOPE_SEED_DEMO=1``) или заранее:

    webscope seed-demo --db data/webscope.db --runs 40

Повторный запуск не плодит дубликаты: пользователь ищется по логину, а у сайта,
у которого уже есть прогоны, новые не добавляются (если не передан ``force``).
"""

from __future__ import annotations

import json
import logging
import os
import sqlite3
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from ..models import Finding, ScanResult, Severity
from .services.site_service import create_organization, get_organizations
from .storage import Storage

LOGGER = logging.getLogger(__name__)

# Значения по умолчанию — те, что просил владелец стенда. Для публичного
# инстанса логин и пароль обязательно переопределять (WEBSCOPE_SEED_EMAIL /
# WEBSCOPE_SEED_PASSWORD): «адин/админ» — это демо-вход, а не защита.
DEFAULT_EMAIL = "адин"
DEFAULT_PASSWORD = "админ"
DEFAULT_RUNS = 40

# Четыре сайта в кабинете: у каждого своя динамика улучшений.
SITES = (
    ("https://demo.webscope.io", "weekly"),
    ("https://shop.webscope.io", "weekly"),
    ("https://blog.webscope.io", "monthly"),
    ("https://landing.webscope.io", "off"),
)

# Находки, которые реально умеет отдавать движок (правила есть в scoring.py,
# поэтому в отчёте у них появляется человеческое объяснение и «что делать»).
CATALOG: tuple[tuple[str, Severity, str, str, str, str, str, str], ...] = (
    (
        "content/image-alt",
        Severity.SERIOUS,
        "Изображение без alt",
        "У <img> нет атрибута alt",
        "main > img.hero",
        "<img class='hero' src='/hero.png'>",
        "https://www.w3.org/WAI/WCAG22/Understanding/non-text-content.html",
        "webscope.content",
    ),
    (
        "forms/control-without-label",
        Severity.MODERATE,
        "Поле формы без подписи",
        "У поля нет <label>",
        "form#lead input[name='email']",
        "<input name='email'>",
        "https://www.w3.org/WAI/WCAG22/Understanding/label-in-name.html",
        "webscope.forms",
    ),
    (
        "links/target-blank-noopener",
        Severity.MODERATE,
        'Ссылка с target="_blank" без rel="noopener"',
        "Открытая вкладка получает доступ к window.opener",
        "footer a[target='_blank']",
        "<a href='https://t.me/x' target='_blank'>Telegram</a>",
        "https://developer.mozilla.org/docs/Web/HTML/Attributes/rel/noopener",
        "webscope.links",
    ),
    (
        "console/error",
        Severity.SERIOUS,
        "Ошибка JavaScript на странице",
        "Uncaught TypeError: Cannot read properties of null (reading 'addEventListener')",
        "script#app",
        "<script id='app' src='/static/app.js'>",
        "",
        "webscope.console",
    ),
    (
        "forms/dead-submit",
        Severity.CRITICAL,
        "Форма не отправляет заявки: кнопка «отправить сообщение» ни к чему не подключена",
        "Кнопка отправки не вызывает обработчик и не отправляет форму",
        "form#lead button[type='submit']",
        "<button type='submit'>Отправить</button>",
        "",
        "webscope.forms",
    ),
    (
        "links/empty-href",
        Severity.MODERATE,
        "Ссылка без адреса",
        "href пустой или '#'",
        "nav a.pricing",
        "<a class='pricing' href='#'>Тарифы</a>",
        "",
        "webscope.links",
    ),
    (
        "content/missing-description",
        Severity.MINOR,
        "Нет meta description",
        "У страницы нет <meta name='description'>",
        "head > meta[name='description']",
        "",
        "",
        "webscope.content",
    ),
    (
        "forms/email-without-autocomplete",
        Severity.MINOR,
        "Email-поле без autocomplete",
        "Браузер не подставит адрес клиента автоматически",
        "form#lead input[name='email']",
        "<input type='email' name='email'>",
        "",
        "webscope.forms",
    ),
)

PAGES = ("/", "/pricing", "/contacts")


@dataclass(frozen=True)
class SeedSummary:
    """Что получилось после наполнения — печатается в лог и CLI."""

    email: str
    user_id: int
    runs_created: int
    runs_total: int
    sites: int

    def as_text(self) -> str:
        return (
            f"демо-данные: пользователь {self.email!r} (id={self.user_id}), "
            f"сайтов {self.sites}, проверок создано {self.runs_created} "
            f"(всего {self.runs_total})"
        )


def _result(url: str, findings: list[Finding], *, pages: int, duration_ms: int) -> ScanResult:
    return ScanResult(
        url=url,
        final_url=url,
        title="Демо-стенд webscope",
        findings=findings,
        pages_scanned=pages,
        duration_ms=duration_ms,
    )


def _insert_run(
    connection: sqlite3.Connection,
    site_id: int,
    result: ScanResult,
    *,
    started_at: datetime,
    duration_ms: int,
) -> int:
    """Пишет прогон и его находки с явными временными метками.

    ``Storage.start_run``/``finish_run`` всегда ставят «сейчас», а истории нужен
    разброс по датам — поэтому строки вставляются напрямую, но в том же формате,
    который читают ``list_runs``/``findings_of`` и страница отчёта.
    """
    raw = json.dumps(result.to_dict(), ensure_ascii=False)
    cursor = connection.execute(
        "INSERT INTO runs (site_id, started_at, finished_at, status, score, pages_scanned, duration_ms, raw)"
        " VALUES (?, ?, ?, 'ok', ?, ?, ?, ?)",
        (
            site_id,
            started_at.isoformat(),
            (started_at + timedelta(milliseconds=duration_ms)).isoformat(),
            result.score,
            result.pages_scanned,
            duration_ms,
            raw,
        ),
    )
    run_id = int(cursor.lastrowid or 0)
    connection.executemany(
        "INSERT INTO findings (run_id, rule, severity, title, message, url, selector, snippet,"
        " source, help_url, details)"
        " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
        [
            (
                run_id,
                finding.rule,
                finding.severity.value,
                finding.title,
                finding.message,
                finding.url,
                finding.selector,
                finding.snippet,
                finding.source,
                finding.help_url,
                json.dumps(finding.details, ensure_ascii=False) if finding.details else None,
            )
            for finding in result.findings
        ],
    )
    return run_id


def _history_for_site(index: int, runs_per_site: int, url: str) -> list[ScanResult]:
    """История одного сайта: от худшего прогона к лучшему.

    Чем новее проверка, тем меньше находок — на графике истории видно, что
    проблемы постепенно закрывают. Так демо-стенд выглядит живым.
    """
    history: list[ScanResult] = []
    span = max(1, runs_per_site - 1)
    for step in range(runs_per_site):
        # Восемь находок в первом прогоне → одна в последнем: балл растёт плавно.
        count = max(1, 8 - (step * (len(CATALOG) - 1)) // span)
        start = (index * 3 + step) % len(CATALOG)
        findings: list[Finding] = []
        for offset in range(count):
            rule, severity, title, message, selector, snippet, help_url, source = CATALOG[
                (start + offset) % len(CATALOG)
            ]
            findings.append(
                Finding(
                    rule=rule,
                    severity=Severity(severity.value),
                    title=title,
                    message=message,
                    url=url + PAGES[offset % len(PAGES)],
                    selector=selector,
                    snippet=snippet,
                    help_url=help_url or None,
                    source=source,
                    details={"seed": True},
                ),
            )
        history.append(
            _result(
                url,
                findings,
                pages=min(12, 3 + step),
                duration_ms=12_000 + step * 2_000 + index * 500,
            ),
        )
    return history


def seed_demo_data(
    storage: Storage,
    *,
    email: str = DEFAULT_EMAIL,
    password: str = DEFAULT_PASSWORD,
    runs: int = DEFAULT_RUNS,
    force: bool = False,
) -> SeedSummary:
    """Создаёт аккаунт, сайты и ``runs`` прогонов проверок.

    Идемпотентно: повторный вызов обновляет пароль аккаунта и не добавляет
    прогоны сайтам, у которых история уже есть (``force=True`` снимает это).
    """
    login = (email or "").strip().lower()
    if not login:
        raise ValueError("нужен логин: email или просто имя вроде «адин»")
    total_runs = max(0, int(runs))

    existing = storage.get_user_by_email(login)
    if existing is None:
        user_id = storage.create_user(login, password)
    else:
        user_id = int(existing["id"])
        # Пароль демо-аккаунта должен совпадать с ожидаемым — иначе вход «не работает».
        storage.set_user_password(user_id, password)

    orgs = get_organizations(storage, owner_id=user_id)
    org = (
        orgs[0]
        if orgs
        else create_organization(
            storage,
            name="Личный кабинет",
            owner_email=login,
            owner_id=user_id,
        )
    )
    storage.set_user_organization(user_id, org.id)

    per_site = max(1, total_runs // len(SITES)) if total_runs else 0
    now = datetime.now(UTC)

    # Сайты создаём до открытия соединения для прогонов: add_site сам коммитит,
    # а вложенная запись в незакоммиченную транзакцию даёт «database is locked».
    sites = []
    for url, schedule in SITES:
        site = storage.get_site_by_url(url)
        if site is None:
            site = storage.add_site(
                url,
                email=None,
                schedule=schedule,
                interval_days=7 if schedule != "off" else 0,
                owner_id=user_id,
                organization_id=org.id,
            )
        sites.append(site)

    created = 0
    with storage._conn() as connection:
        for index, ((url, schedule), site) in enumerate(zip(SITES, sites, strict=True)):
            has_runs = connection.execute(
                "SELECT 1 FROM runs WHERE site_id = ? LIMIT 1",
                (site.id,),
            ).fetchone()
            if has_runs and not force:
                continue
            history = _history_for_site(index, per_site, url)
            # Раз в две недели — примерно 5 месяцев истории на 10 прогонов.
            spacing = timedelta(days=14)
            for step, result in enumerate(history):
                age = len(history) - 1 - step
                started_at = now - timedelta(days=1) - spacing * age - timedelta(hours=index)
                _insert_run(
                    connection,
                    site.id,
                    result,
                    started_at=started_at,
                    duration_ms=result.duration_ms,
                )
                created += 1
        connection.commit()

    for (url, schedule), site in zip(SITES, sites, strict=True):
        if schedule == "off":
            continue
        storage.update_site(site.id, next_run_at=(now + timedelta(days=7)).isoformat())

    runs_total = 0
    for url, _schedule in SITES:
        site = storage.get_site_by_url(url)
        if site is not None:
            runs_total += len(storage.list_runs(site.id, limit=1000))

    summary = SeedSummary(
        email=login,
        user_id=user_id,
        runs_created=created,
        runs_total=runs_total,
        sites=len(SITES),
    )
    LOGGER.info(summary.as_text())
    return summary


def demo_seed_enabled() -> bool:
    """Включено ли автонаполнение при старте (``WEBSCOPE_SEED_DEMO=1``)."""
    return (os.environ.get("WEBSCOPE_SEED_DEMO") or "").strip().lower() in {"1", "true", "yes", "on"}


def seed_from_env(storage: Storage) -> SeedSummary | None:
    """Создаёт демо-данные при старте, если задан ``WEBSCOPE_SEED_DEMO``.

    Нужно ровно для одного случая: платформа подняла контейнер с пустым диском,
    и вместо «зарегистрируйтесь заново» стенд сразу открывается с историей.
    """
    if not demo_seed_enabled():
        return None
    if storage.count_users() > 0:
        # Рабочий стенд не трогаем: автонаполнение — только для пустой базы,
        # то есть ровно после деплоя, который потерял файл.
        LOGGER.info("WEBSCOPE_SEED_DEMO=1, но пользователи уже есть — наполнение пропущено")
        return None
    raw_runs = (os.environ.get("WEBSCOPE_SEED_RUNS") or "").strip()
    try:
        runs = int(raw_runs) if raw_runs else DEFAULT_RUNS
    except ValueError:
        runs = DEFAULT_RUNS
    return seed_demo_data(
        storage,
        email=(os.environ.get("WEBSCOPE_SEED_EMAIL") or DEFAULT_EMAIL).strip(),
        password=os.environ.get("WEBSCOPE_SEED_PASSWORD") or DEFAULT_PASSWORD,
        runs=runs,
    )


__all__ = [
    "DEFAULT_EMAIL",
    "DEFAULT_PASSWORD",
    "DEFAULT_RUNS",
    "SeedSummary",
    "demo_seed_enabled",
    "seed_demo_data",
    "seed_from_env",
]
