"""Планировщик регулярных проверок.

Работает как asyncio-таска рядом с веб-приложением: раз в ``check_interval``
секунд смотрит, каким сайтам пора делать прогон, и запускает проверки в фоне.
Проверка выполняется в отдельном потоке — синхронный Playwright нельзя
вызывать из потока с работающим event loop.
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field, replace
from datetime import UTC, datetime, timedelta

from ..models import AuthCredentials, ScanResult
from ..scanner import scan_site
from .alerts import notify
from .storage import Run, Site, Storage

LOGGER = logging.getLogger("webscope.scheduler")

SCHEDULES = {
    "off": 0,
    "daily": 1,
    "weekly": 7,
    "monthly": 30,
}


# Обход по умолчанию: 30 страниц и глубина 3. Прежние 20/2 были лимитом
# «бесплатного» тарифа — пока доступ полный, обходим сайт шире.
DEFAULT_MAX_PAGES = 30
DEFAULT_DEPTH = 3


@dataclass
class ScanOptions:
    """Параметры проверки сайта для веб-версии."""

    max_pages: int = DEFAULT_MAX_PAGES
    depth: int = DEFAULT_DEPTH
    timeout_ms: int = 30_000
    allow_private: bool = False
    checks: list[str] | None = None
    # общий лимит времени прогона, секунд; None — взять из WEBSCOPE_SCAN_TIMEOUT
    timeout_s: float | None = None
    # вход на защищённый сайт: подставляется из настроек сайта перед прогоном
    auth: AuthCredentials | None = None
    # инкрементальное сканирование: если задано — проверяем только эти URL
    target_urls: list[str] | None = None


@dataclass
class CrawlOutcome:
    """Результат обхода: находки плюс техническая информация."""

    result: ScanResult
    pages_found: int = 0
    templates: int = 0
    extra: dict = field(default_factory=dict)


def default_scanner(url: str, options: ScanOptions) -> CrawlOutcome:
    """Стандартная проверка сайта: обход + проверка по одной странице шаблона."""
    result, crawl_result = scan_site(
        url,
        max_pages=options.max_pages,
        max_depth=options.depth,
        timeout_ms=options.timeout_ms,
        allow_private=options.allow_private,
        checks=options.checks,
        auth=options.auth,
        time_budget_s=options.timeout_s,
        start_urls=options.target_urls,
    )
    return CrawlOutcome(
        result=result,
        pages_found=len(crawl_result.pages),
        templates=len(crawl_result.templates),
    )


class Monitor:
    """Прогоняет проверки по сайтам и рассылает алерты о дельтах."""

    def __init__(
        self,
        storage: Storage,
        options: ScanOptions | None = None,
        *,
        scanner_func=default_scanner,
        notifier=None,
    ) -> None:
        self.storage = storage
        self.options = options or ScanOptions()
        self.scanner_func = scanner_func
        self.notifier = notifier or notify

    def schedule_next(self, site: Site) -> str | None:
        """Ставит дату следующего прогона по расписанию сайта."""
        days = SCHEDULES.get(site.schedule, 0)
        if days <= 0:
            self.storage.update_site(site.id, next_run_at=None)
            return None
        next_run = datetime.now(UTC) + timedelta(days=days)
        self.storage.update_site(site.id, next_run_at=next_run.isoformat())
        return next_run.isoformat()

    def begin(self, site: Site) -> Run:
        """Открывает прогон (строка в БД) и сразу переносит следующий запуск.

        Прогон открывается до самой проверки, чтобы веб-интерфейс сразу видел
        состояние «идёт проверка».
        """
        # Сбрасываем старые stuck-прогоны (trial-машины останавливаются
        # и не маркируются), чтобы не расходовать слоты max_concurrent_scans.
        self.storage.reconcile_running(error="прогон прерван: новый запуск проверки")
        self.storage.reconcile_stale_running(max_minutes=10)
        run = self.storage.start_run(site.id)
        self.schedule_next(site)
        return run

    def execute(self, site: Site, run: Run) -> Run:
        """Выполняет проверку, сохраняет результат, шлёт алерты о смене состояния.

        Алерты идут по переходам: падение (было не-ошибка → ошибка) и
        восстановление (ошибка → успех), плюс обычная дельта новых проблем.
        Без падений мониторинг молчит ровно тогда, когда нельзя, — владелец
        узнаёт о поломке только из интерфейса.
        """
        # у каждого сайта свои креды — собираем свои опции, общие не трогаем
        options = replace(self.options, auth=site.auth_credentials())
        # предыдущий завершённый прогон: текущий ещё 'running' и не учитывается
        previous = self.storage.latest_run(site.id)
        was_failing = previous is not None and previous.status == "error"
        try:
            outcome = self.scanner_func(site.url, options)
        except Exception as exc:  # noqa: BLE001 - прогон не должен ронять планировщик
            LOGGER.warning("проверка %s не удалась: %s", site.url, exc)
            failed = self.storage.fail_run(run.id, f"{type(exc).__name__}: {exc}")
            # повторное падение подряд не алертим — иначе отладка входа
            # или неделя лежащего сайта зафлудит почту
            if not was_failing:
                self._alert(site, error=failed.error or "причина неизвестна")
            return failed

        stored = self.storage.finish_run(run.id, outcome.result)
        diff = self.storage.diff_with_previous(stored)
        # алертим и о новых проблемах, и о том, что старые стали серьёзнее:
        # регрессия без новых находок иначе остаётся незамеченной
        if diff is not None and (diff.new_findings or diff.worsened_findings):
            self._alert(site, diff=diff)
        elif was_failing:
            # после падений важно услышать, что контроль над сайтом вернулся
            self._alert(site, recovered_score=stored.score)
        return stored

    def _alert(self, site: Site, **kwargs) -> None:
        """Шлёт алерт; ошибка канала не должна ломать прогон."""
        try:
            sent = self.notifier(
                site_url=site.url,
                email=site.email,
                telegram_chat=site.telegram_chat,
                **kwargs,
            )
        except Exception:
            LOGGER.exception("алерт по %s не отправился", site.url)
            return
        if sent:
            LOGGER.info("алерт по %s отправлен: %s", site.url, ", ".join(sent))

    def run_site(self, site: Site) -> Run:
        """Полный цикл: открыть прогон → проверить → сохранить → сообщить."""
        return self.execute(site, self.begin(site))


class Scheduler:
    """Цикл: раз в ``check_interval`` секунд проверяет, кому пора запускаться."""

    def __init__(self, monitor: Monitor, storage: Storage, *, check_interval: int = 300) -> None:
        self.monitor = monitor
        self.storage = storage
        self.check_interval = check_interval
        self._task: asyncio.Task | None = None

    async def run_due(self) -> list[Run]:
        """Запускает проверки для сайтов, которым подошло время."""
        runs: list[Run] = []
        for site in self.storage.due_sites():
            runs.append(await asyncio.to_thread(self.monitor.run_site, site))
        return runs

    async def run_forever(self) -> None:
        while True:
            try:
                await self.run_due()
            except asyncio.CancelledError:
                raise
            except Exception:
                LOGGER.exception("ошибка в цикле планировщика")
            await asyncio.sleep(self.check_interval)

    def start(self) -> asyncio.Task:
        """Запускает фоновую задачу (если ещё не запущена)."""
        if self._task is None or self._task.done():
            self._task = asyncio.create_task(self.run_forever())
        return self._task

    async def stop(self) -> None:
        """Останавливает фоновую задачу."""
        if self._task is not None:
            self._task.cancel()
            try:
                await self._task
            except asyncio.CancelledError:
                pass
            self._task = None
