"""Free-заглушка: 5 находок по серьёзности + «осталось N, смените тариф».

Заглушка выключена по умолчанию (пилот — полный доступ): включается только
явным ``WEBSCOPE_FREE_LIMIT``. Ниже проверяем и сам механизм, и то, что без
переменной отчёт не режется.
"""

from __future__ import annotations

import pytest

from webscope.webapp.views import FREE_FINDING_LIMIT, apply_free_limit, apply_free_limit_enabled


@pytest.fixture(autouse=True)
def _no_env_limit(monkeypatch):
    """Тесты механизма не должны зависеть от окружения прогона."""
    monkeypatch.delenv("WEBSCOPE_FREE_LIMIT", raising=False)


def _problem(sev, rule, n=1):
    return {
        "severity": sev,
        "rule": rule,
        "meaning": rule,
        "fix": "fix",
        "count": n,
        "pages_count": 1,
        "selector": "",
        "snippet": "",
        "message": "",
        "source": "",
        "help_url": "",
        "details": {},
        "id": None,
        "url": "",
    }


def _view():
    return {
        "total": 8,
        "external_total": 1,
        "has_external": True,
        "blockers": [],
        "actions": [],
        "diff": None,
        "score": 50,
        "groups": [
            {"title": "crit", "key": "critical", "count": 1, "problems": [_problem("critical", "forms/dead-submit")]},
            {"title": "ser", "key": "serious", "count": 1, "problems": [_problem("serious", "a11y/color-contrast")]},
            {
                "title": "mod",
                "key": "moderate",
                "count": 2,
                "problems": [
                    _problem("moderate", "content/missing-canonical"),
                    _problem("moderate", "content/missing-structured-data"),
                ],
            },
            {
                "title": "min",
                "key": "minor",
                "count": 4,
                "problems": [_problem("minor", f"minor/{i}") for i in range(4)],
            },
            {"title": "ext", "key": "external", "count": 1, "problems": [_problem("external", "links/external", 1)]},
            {"title": "fp", "key": "fp", "count": 1, "problems": [_problem("minor", "fp/x", 1)]},
        ],
    }


def test_no_truncation_when_under_limit():
    small = {
        "total": 3,
        "groups": [
            {"title": "m", "key": "minor", "count": 3, "problems": [_problem("minor", f"m{i}") for i in range(3)]}
        ],
    }
    out = apply_free_limit(small, limit=5)
    assert out["free_stub"] is None
    assert sum(len(g["problems"]) for g in out["groups"]) == 3


def test_full_access_by_default():
    """Пилот: без WEBSCOPE_FREE_LIMIT отчёт не режется и баннера нет."""
    assert apply_free_limit_enabled() is False
    v = _view()
    out = apply_free_limit(v)
    assert out["free_stub"] is None
    assert [len(g["problems"]) for g in out["groups"]] == [len(g["problems"]) for g in v["groups"]]
    assert [len(g["problems"]) for g in out["groups"]] == [len(g["problems"]) for g in v["groups"]]


def test_stub_can_be_enabled_with_env(monkeypatch):
    monkeypatch.setenv("WEBSCOPE_FREE_LIMIT", "5")
    assert apply_free_limit_enabled() is True


def test_default_threshold_is_five():
    assert FREE_FINDING_LIMIT == 5


def test_truncates_to_five_by_severity_and_reports_hidden():
    v = _view()
    out = apply_free_limit(v, limit=5)
    own = [g for g in out["groups"] if g["key"] in ("critical", "serious", "moderate", "minor")]
    shown = sum(len(g["problems"]) for g in own)
    assert shown == 5
    stub = out["free_stub"]
    assert stub["shown"] == 5
    # own findings in groups = 1 + 1 + 2 + 4 = 8; total field preserved
    assert stub["hidden"] == 3
    assert out["total"] == 8  # не трогаем общее число
    # order: critical, serious, then moderate(s), then minor
    keys = [g["key"] for g in own]
    assert keys == ["critical", "serious", "moderate", "minor"]
    assert len(own[2]["problems"]) == 2  # both moderates
    # external + fp preserved
    assert any(g["key"] == "external" for g in out["groups"])
    assert any(g["key"] == "fp" for g in out["groups"])
    # actions/blockers/diff/score untouched
    assert out["actions"] == [] and out["score"] == 50


def test_sample_one_critical_two_moderate_two_minor():
    v = {
        "total": 5,
        "groups": [
            {"title": "c", "key": "critical", "count": 1, "problems": [_problem("critical", "c")]},
            {
                "title": "m",
                "key": "moderate",
                "count": 2,
                "problems": [_problem("moderate", "m1"), _problem("moderate", "m2")],
            },
            {"title": "n", "key": "minor", "count": 2, "problems": [_problem("minor", "n1"), _problem("minor", "n2")]},
        ],
    }
    out = apply_free_limit(v, limit=5)
    assert out["free_stub"] is None  # ровно 5, нечего скрывать
    assert sum(len(g["problems"]) for g in out["groups"]) == 5


def test_breakdown_counts_and_text():
    v = _view()
    out = apply_free_limit(v, limit=5)
    b = out["free_stub"]["breakdown"]
    assert b["критические"] == 1
    assert b["существенные"] == 1
    assert b["средние"] == 2
    assert b["малые"] == 1
    assert "1 критическая" in out["free_stub"]["breakdown_text"]
    assert "1 существенная" in out["free_stub"]["breakdown_text"]
    assert "2 средние" in out["free_stub"]["breakdown_text"]
    assert "1 малая" in out["free_stub"]["breakdown_text"]


def test_does_not_mutate_input():
    v = _view()
    snapshot = [len(g["problems"]) for g in v["groups"]]
    apply_free_limit(v, limit=1)
    assert [len(g["problems"]) for g in v["groups"]] == snapshot


def test_zero_limit_means_no_limit():
    """0 — это «без ограничений»: отчёт отдаётся целиком."""
    v = _view()
    out = apply_free_limit(v, limit=0)
    assert out["free_stub"] is None
    assert [len(g["problems"]) for g in out["groups"]] == [len(g["problems"]) for g in v["groups"]]


def test_limit_one_keeps_external_groups():
    v = _view()
    out = apply_free_limit(v, limit=1)
    assert any(g["key"] == "external" for g in out["groups"])  # внешние не режем


def test_env_limit(monkeypatch):
    monkeypatch.setenv("WEBSCOPE_FREE_LIMIT", "2")
    v = _view()
    out = apply_free_limit(v)
    assert out["free_stub"]["shown"] == 2
    assert out["free_stub"]["limit"] == 2
