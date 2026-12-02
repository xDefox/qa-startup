"""Демо-наполнение базы: аккаунт «адин», сайты и история проверок.

Проверяем то, зачем это нужно владельцу стенда: база лежит в `data/webscope.db`,
в неё можно войти простым логином (не email) и в кабинете сразу есть история.
"""

from __future__ import annotations

import sqlite3
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from webscope.webapp.app import create_app
from webscope.webapp.seed import DEFAULT_EMAIL, DEFAULT_PASSWORD, seed_demo_data, seed_from_env
from webscope.webapp.storage import Storage


def _db(tmp_path: Path) -> Path:
    return tmp_path / "webscope.db"


def _runs(db: Path) -> int:
    with sqlite3.connect(db) as connection:
        return int(connection.execute("SELECT COUNT(*) FROM runs").fetchone()[0])


def test_seed_creates_account_and_runs(tmp_path: Path) -> None:
    db = _db(tmp_path)
    storage = Storage(db)
    try:
        summary = seed_demo_data(storage, runs=40)
    finally:
        storage.close()

    assert summary.email == DEFAULT_EMAIL
    assert summary.runs_created == 40
    assert summary.runs_total == 40
    assert _runs(db) == 40

    storage = Storage(db)
    try:
        user = storage.get_user_by_email(DEFAULT_EMAIL)
        assert user is not None
        assert storage.verify_user_password(DEFAULT_EMAIL, DEFAULT_PASSWORD) is not None
        sites = [storage.get_site(site_id) for site_id in (1, 2, 3, 4)]
        assert all(site is not None and site.owner_id == user["id"] for site in sites)
        # у каждого сайта своя история — иначе график динамики бессмысленен
        assert all(len(storage.list_runs(site.id, limit=100)) == 10 for site in sites)
        latest = storage.latest_ok_run(sites[0].id)
        assert latest is not None and latest.score is not None
        assert storage.findings_of(latest.id), "у прогона должны быть находки для отчёта"
    finally:
        storage.close()


def test_seed_is_idempotent(tmp_path: Path) -> None:
    db = _db(tmp_path)
    storage = Storage(db)
    try:
        seed_demo_data(storage, runs=40)
        second = seed_demo_data(storage, runs=40)
        assert second.runs_created == 0
        assert second.runs_total == 40
    finally:
        storage.close()
    assert _runs(db) == 40


def test_seed_accepts_custom_credentials_and_bad_email_style_login(tmp_path: Path) -> None:
    db = _db(tmp_path)
    storage = Storage(db)
    try:
        summary = seed_demo_data(storage, email="Owner@Example.com", password="strong-password-1", runs=8)
        assert summary.email == "owner@example.com"
        assert storage.verify_user_password("owner@example.com", "strong-password-1") is not None
    finally:
        storage.close()


def test_seed_rejects_empty_login(tmp_path: Path) -> None:
    storage = Storage(_db(tmp_path))
    try:
        with pytest.raises(ValueError):
            seed_demo_data(storage, email="   ")
    finally:
        storage.close()


def test_seed_from_env_only_fills_empty_base(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("WEBSCOPE_SEED_DEMO", "1")
    monkeypatch.delenv("WEBSCOPE_SEED_EMAIL", raising=False)
    monkeypatch.delenv("WEBSCOPE_SEED_PASSWORD", raising=False)
    monkeypatch.setenv("WEBSCOPE_SEED_RUNS", "12")

    storage = Storage(_db(tmp_path))
    try:
        summary = seed_from_env(storage)
        assert summary is not None and summary.runs_total == 12
        # второй старт на заполненной базе ничего не дублирует и не меняет пароль
        assert seed_from_env(storage) is None
        assert storage.verify_user_password(DEFAULT_EMAIL, DEFAULT_PASSWORD) is not None
    finally:
        storage.close()


def test_seed_from_env_is_off_by_default(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("WEBSCOPE_SEED_DEMO", raising=False)
    storage = Storage(_db(tmp_path))
    try:
        assert seed_from_env(storage) is None
        assert storage.count_users() == 0
    finally:
        storage.close()


def test_login_with_plain_name_and_history_render(tmp_path: Path, stub_scanner, monkeypatch) -> None:
    """Логин «адин» (не email) проходит вход, и кабинет показывает историю."""
    monkeypatch.delenv("WEBSCOPE_AUTH_PASSWORD", raising=False)
    db = _db(tmp_path)
    storage = Storage(db)
    try:
        seed_demo_data(storage, runs=8)
    finally:
        storage.close()

    app = create_app(db_path=db, scanner_func=stub_scanner, notifier=lambda **kwargs: [])
    with TestClient(app) as client:
        login = client.post(
            "/auth/login",
            data={"email": "Адин", "password": DEFAULT_PASSWORD},
            follow_redirects=False,
        )
        assert login.status_code == 303, login.text

        dashboard = client.get("/dashboard")
        assert dashboard.status_code == 200
        assert "demo.webscope.io" in dashboard.text

        history = client.get("/sites/1/history")
        assert history.status_code == 200
        assert history.text.count("/runs/") == 2  # по 2 прогона на сайт при runs=8

        site = client.get("/sites/1")
        assert site.status_code == 200
        assert "оценка" in site.text.lower()
