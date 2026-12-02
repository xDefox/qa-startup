"""Полный доступ на время пилота: без лимитов на проверки и без подписки.

Пользователь просил «убрать все лимиты на проверки — и по страницам, и по
наличию подписки». Здесь зафиксировано поведение по умолчанию: лимитов нет,
разовый скан не требует пакета, отчёт не режется до пяти находок.
"""

from __future__ import annotations

from pathlib import Path

import pytest
from conftest import sign_in
from fastapi.testclient import TestClient

from webscope.webapp.app import create_app
from webscope.webapp.limits import RateLimiter, max_concurrent_scans, rate_limit
from webscope.webapp.routes.api import DEFAULT_ONESHOT_PAGES
from webscope.webapp.scheduler import DEFAULT_DEPTH, DEFAULT_MAX_PAGES, ScanOptions


@pytest.fixture
def app(tmp_path: Path, stub_scanner, monkeypatch: pytest.MonkeyPatch):
    for name in ("WEBSCOPE_RATE_LIMIT", "WEBSCOPE_MAX_CONCURRENT_SCANS", "WEBSCOPE_FREE_LIMIT"):
        monkeypatch.delenv(name, raising=False)
    monkeypatch.delenv("WEBSCOPE_AUTH_PASSWORD", raising=False)
    return create_app(db_path=tmp_path / "db.sqlite", scanner_func=stub_scanner, notifier=lambda **kw: [])


def test_limits_are_off_by_default(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("WEBSCOPE_RATE_LIMIT", raising=False)
    monkeypatch.delenv("WEBSCOPE_MAX_CONCURRENT_SCANS", raising=False)
    assert rate_limit() == 0
    assert max_concurrent_scans() == 0


def test_zero_limit_means_unlimited() -> None:
    limiter = RateLimiter(0, 60.0)
    assert limiter.unlimited
    for _ in range(500):
        assert limiter.allow("client")
    assert limiter._events == {}  # окно не заполняется — память не растёт


def test_default_scan_options_are_wider() -> None:
    options = ScanOptions()
    assert (options.max_pages, options.depth) == (DEFAULT_MAX_PAGES, DEFAULT_DEPTH)
    assert options.max_pages >= 30
    assert DEFAULT_ONESHOT_PAGES >= 30


def test_scan_loop_is_not_rate_limited(app, monkeypatch: pytest.MonkeyPatch) -> None:
    """Десяток проверок подряд с одного адреса проходит без 429."""
    monkeypatch.delenv("WEBSCOPE_RATE_LIMIT", raising=False)
    with TestClient(app) as client:
        sign_in(client)
        statuses = [
            client.post("/sites", data={"url": f"example{index}.com"}, follow_redirects=False).status_code
            for index in range(10)
        ]
    assert statuses == [303] * 10


def test_oneshot_runs_without_scan_package(app) -> None:
    """Разовый скан не требует пакета: раньше был 402 «Нет активного пакета»."""
    storage = app.state.webscope.storage
    with TestClient(app) as client:
        sign_in(client)
        orgs = client.get("/api/organizations").json()["organizations"]
        response = client.post(
            "/api/scan/oneshot",
            json={
                "url": "https://example.com",
                "organization_id": orgs[0]["id"],
                "checks": ["a11y"],
            },
        )
    assert response.status_code == 202, response.text
    payload = response.json()
    assert payload["status"] == "started"
    assert "package_scans_left" not in payload
    assert storage.get_active_package_for_org(orgs[0]["id"]) is None


def test_report_is_not_truncated_for_unpaid_org(app) -> None:
    """Отчёт без подписки отдаётся целиком: баннера «смените тариф» нет."""
    storage = app.state.webscope.storage
    with TestClient(app) as client:
        sign_in(client)
        site = storage.add_site("https://example.com/", owner_id=1, organization_id=1)
        from webscope.models import Finding, ScanResult, Severity

        run = storage.start_run(site.id)
        storage.finish_run(
            run.id,
            ScanResult(
                url="https://example.com/",
                pages_scanned=3,
                findings=[
                    Finding(
                        rule=f"forms/field-{index}",
                        severity=Severity.MODERATE,
                        title="Поле без name",
                        message="нет name",
                        url="https://example.com/",
                        selector=f"input#{index}",
                    )
                    for index in range(9)
                ],
            ),
        )
        page = client.get(f"/sites/{site.id}")
    assert page.status_code == 200
    assert "смените тариф" not in page.text
    assert "Показано" not in page.text
