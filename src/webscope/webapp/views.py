"""Данные для страницы отчёта: группы находок, блокеры, план действий, дифф.

Функции здесь ничего не знают про HTTP: на вход строка прогона из хранилища,
на выход словари для шаблона. Поэтому их можно проверять без веб-приложения.
"""

from __future__ import annotations

import os

from ..models import ScanResult, Severity
from ..pages import page_notes
from ..scoring import group_by_rule, is_false_positive, is_site_defect, plain_impact, score_label, top_actions
from .storage import Run, Storage

BLOCKER_RULE = "interaction/button-blocked"

SEVERITY_GROUPS = (
    (Severity.CRITICAL, "Критично — сайт работает неправильно", "critical"),
    (Severity.SERIOUS, "Существенно — часть клиентов теряется", "serious"),
    (Severity.MODERATE, "Желательно — стоит поправить", "moderate"),
    (Severity.MINOR, "Мелочи — на ваше усмотрение", "minor"),
)

# Третья категория находок: ошибки на чужих доменах (счётчики, карты, реклама).
# Показываем их отдельной группой, чтобы в таблице были видны все находки,
# но не путались с дефектами сайта.
EXTERNAL_TITLE = "Замечания сканирования — не дефекты сайта (чужие виджеты)"

FP_TITLE = "Ложные срабатывания (FP) — исключены из оценки и плана действий"

SCHEDULE_LABELS = {
    "off": "выключено",
    "daily": "каждый день",
    "weekly": "каждую неделю",
    "monthly": "каждый месяц",
}

# Подписи для select: в отличие от SCHEDULE_LABELS, это не продолжение
# фразы «Расписание проверок: …», а самостоятельные варианты выбора.
SCHEDULE_OPTIONS = {
    "off": "Только вручную",
    "daily": "Каждый день",
    "weekly": "Каждую неделю",
    "monthly": "Каждый месяц",
}

SEVERITY_LABELS = {
    "critical": "критично",
    "serious": "существенно",
    "moderate": "желательно",
    "minor": "мелочь",
    "external": "виджет",
}


def problem_view(group: dict) -> dict:
    """Одна проблема для шаблона: что, где и как проверить."""
    rep = group.get("representative")
    details = getattr(rep, "details", None) or {}
    source = details.get("location") or details.get("location_url") or details.get("resource") or ""
    if not source:
        checker = getattr(rep, "source", "") or ""
        # внутренние пометки вида «webscope.forms» пользователю не интересны
        source = "" if checker.startswith("webscope") else checker
    severity = getattr(rep, "severity", None)
    return {
        "severity": getattr(severity, "value", str(severity or "")),
        "severity_label": SEVERITY_LABELS.get(getattr(severity, "value", ""), getattr(severity, "value", "")),
        "meaning": group["meaning"],
        "fix": group["fix"],
        "url": ", ".join(group["examples"]) if group["examples"] else "",
        "pages_count": group["pages_count"],
        "count": group["count"],
        "rule": group["rule"],
        "selector": getattr(rep, "selector", None) or "",
        "snippet": getattr(rep, "snippet", None) or "",
        "message": getattr(rep, "message", None) or "",
        "source": source,
        "help_url": getattr(rep, "help_url", None) or "",
        "details": details,  # <-- added for FP button and template access
        "id": getattr(rep, "id", None),  # database ID for FP button
    }


# --- Free-тариф: заглушка «5 находок, остальное — за тарифом» -----------------
# Находка = уникальное правило × страница (см. docs/ECONOMICS.md). Для бесплатного
# доступа (незарегистрированные/без активной подписки/пакета) показываем первые
# FREE_FINDING_LIMIT находок по серьёзности; остальное скрыто с предложением
# сменить тариф. Балл, блокеры, план действий, дифф, внешние/FP группы не режем.
# Полный отчёт/выгрузки гейтятся отдельно (см. docs); здесь — отображение.


def _free_limit() -> int:
    """Сколько находок показывает бесплатный доступ.

    ``WEBSCOPE_FREE_LIMIT`` не задан или 0 — ограничения нет (0 = все находки,
    полный доступ). Отрицательное/мусорное значение — безопасный дефолт.
    """
    raw = (os.environ.get("WEBSCOPE_FREE_LIMIT") or "").strip()
    if not raw:
        return 0
    try:
        value = int(raw)
    except ValueError:
        return FREE_FINDING_LIMIT
    return value if value >= 0 else FREE_FINDING_LIMIT


def apply_free_limit_enabled() -> bool:
    """Нужно ли резать отчёт: включается только явным ``WEBSCOPE_FREE_LIMIT``.

    Пока идёт пилот, доступ полный — ни подписка, ни пакет сканов не нужны.
    """
    return _free_limit() > 0


# Порог для явно включённой заглушки: ровно то число, что было в платном тарифе.
FREE_FINDING_LIMIT = 5

# Порядок показа: критично → существенно → средние (moderate) → малые → внешние.
_SEVERITY_RANK = {
    Severity.CRITICAL.value: 0,
    Severity.SERIOUS.value: 1,
    Severity.MODERATE.value: 2,
    Severity.MINOR.value: 3,
    "external": 4,
}
_KEEP_GROUP_KEYS = ("critical", "serious", "moderate", "minor")
# серьёзность -> (ключ breakdown, формы ед/число: 1 / 2-4 / 5+)
_BREAKDOWN_FORMS = {
    Severity.CRITICAL.value: ("критические", ("критическая", "критические", "критических")),
    Severity.SERIOUS.value: ("существенные", ("существенная", "существенные", "существенных")),
    Severity.MODERATE.value: ("средние", ("средняя", "средние", "средних")),
    Severity.MINOR.value: ("малые", ("малая", "малые", "малых")),
}
_BREAKDOWN_LABELS = {sev: forms[0] for sev, forms in _BREAKDOWN_FORMS.items()}


def _ru_plural(number: int, one: str, few: str, many: str) -> str:
    """Русская форма слова по числу: 1 / 2-4 / 5+ (как `ru_plural` в presentation)."""
    n = abs(int(number))
    if n % 10 == 1 and n % 100 != 11:
        return one
    if 2 <= n % 10 <= 4 and not 12 <= n % 100 <= 14:
        return few
    return many


def _breakdown_text(kept: list) -> str:
    counts = {sev: 0 for sev in _BREAKDOWN_FORMS}
    for _group, problem in kept:
        sev = problem.get("severity", "")
        if sev in counts:
            counts[sev] += 1
    parts = []
    for sev, (_key, forms) in _BREAKDOWN_FORMS.items():
        n = counts[sev]
        if n:
            parts.append(f"{n} {_ru_plural(n, *forms)}")
    return " · ".join(parts)


def apply_free_limit(view: dict | None, limit: int | None = None) -> dict | None:
    """Возвращает копию `view` с ограничением находок для Free; не мутирует вход.

    `limit=None` → `_free_limit()` (env `WEBSCOPE_FREE_LIMIT`, по умолчанию без лимита).
    `limit<=0` → ограничения нет, возвращаем отчёт как есть (полный доступ).
    Ставит `view["free_stub"]`: None (не нужна) или
    {shown, hidden, total, limit, breakdown{critical,serious,moderate,minor}}.
    """
    if not view:
        return view
    lim = _free_limit() if limit is None else int(limit)
    if lim <= 0:
        # Полный доступ: не режем, но шаблон ждёт ключ `free_stub`.
        out = dict(view)
        out["free_stub"] = None
        return out

    own_groups = [g for g in view.get("groups", []) if g.get("key") in _KEEP_GROUP_KEYS]
    other_groups = [g for g in view.get("groups", []) if g.get("key") not in _KEEP_GROUP_KEYS]

    # собрать own-находки по серьёзности (стабильно, сохраняя порядок внутри группы)
    flat = []
    for group in own_groups:
        for problem in group.get("problems", []):
            flat.append((group, problem))
    flat.sort(key=lambda gp: _SEVERITY_RANK.get(gp[1].get("severity", ""), 3))

    total_own = len(flat)
    kept = flat[:lim]

    # пересобрать own-группы из оставшихся, сохраняя порядок severity-групп
    new_own = []
    for group in own_groups:
        problems = [p for (g, p) in kept if g is group]
        if not problems:
            continue
        ng = dict(group)
        ng["problems"] = problems
        # count у группы = число правил; после обрезки отражаем показанные
        ng["count"] = len(problems)
        new_own.append(ng)

    # порядок severity-групп как в SEVERITY_GROUPS
    new_own.sort(key=lambda g: _SEVERITY_RANK.get(_group_severity(g), 3))

    shown = len(kept)
    hidden = max(0, total_own - shown)
    breakdown = {key: 0 for key in _BREAKDOWN_LABELS.values()}
    for _group, problem in kept:
        sev = problem.get("severity", "")
        label = _BREAKDOWN_LABELS.get(sev)
        if label:
            breakdown[label] += 1
    breakdown_text = _breakdown_text(kept)

    out = dict(view)
    out["groups"] = new_own + other_groups
    out["free_stub"] = (
        None
        if hidden <= 0
        else {
            "shown": shown,
            "hidden": hidden,
            "total": total_own,
            "limit": lim,
            "breakdown": breakdown,
            "breakdown_text": breakdown_text,
        }
    )
    return out


def _group_severity(group: dict) -> str:
    return group.get("key", "")


def build_report_view(storage: Storage, run: Run) -> dict:
    """Готовит данные для страницы отчёта: группы, план действий, дифф."""
    findings = storage.findings_as_models(run.id)

    blocker_groups = group_by_rule([f for f in findings if f.rule == BLOCKER_RULE and not is_false_positive(f)])
    blockers = [problem_view(group) for group in blocker_groups]

    # Находки делятся на ЧЕТЫРЕ категории:
    # 1) проблемы самого сайта (блокеры кликов — отдельной карточкой),
    # 2) мелочи сайта,
    # 3) замечания сканирования — ошибки на чужих доменах,
    # 4) ложные срабатывания (FP) — исключены из скора и плана действий.
    own = [finding for finding in findings if is_site_defect(finding) and not is_false_positive(finding)]
    fp_findings = [finding for finding in findings if is_site_defect(finding) and is_false_positive(finding)]
    external = [finding for finding in findings if not is_site_defect(finding)]
    groups = []
    for severity, title, key in SEVERITY_GROUPS:
        items = group_by_rule(
            [finding for finding in own if finding.severity == severity and finding.rule != BLOCKER_RULE],
        )
        if not items:
            continue
        groups.append(
            {
                "title": title,
                "key": key,
                "count": len(items),
                "problems": [problem_view(group) for group in items],
            },
        )
    external_items = group_by_rule(external)
    if external_items:
        groups.append(
            {
                "title": EXTERNAL_TITLE,
                "key": "external",
                "count": len(external_items),
                "problems": [problem_view(group) for group in external_items],
            },
        )
    fp_items = group_by_rule(fp_findings)
    if fp_items:
        groups.append(
            {
                "title": FP_TITLE,
                "key": "fp",
                "count": len(fp_items),
                "problems": [problem_view(group) for group in fp_items],
            },
        )

    actions = [
        {
            "meaning": plain_impact(finding)[0],
            "fix": plain_impact(finding)[1],
            "url": finding.url,
            "selector": finding.selector or "",
        }
        for finding in top_actions(own, limit=3)
    ]

    diff = storage.diff_with_previous(run)
    diff_view = None
    if diff is not None:
        diff_view = {
            "delta": diff.score_after - diff.score_before,
            "score_before": diff.score_before,
            "score_after": diff.score_after,
            "new": [
                {
                    "title": entry.title,
                    "url": entry.url,
                    "severity": entry.severity_after,
                    "severity_label": SEVERITY_LABELS.get(
                        entry.severity_after or "",
                        entry.severity_after or "",
                    ),
                }
                for entry in diff.new_findings[:10]
            ],
            "fixed": [{"title": entry.title, "url": entry.url} for entry in diff.fixed_findings[:10]],
            "new_count": len(diff.new_findings),
            "fixed_count": len(diff.fixed_findings),
        }

    score = run.score if run.score is not None else 100
    return {
        "run": run,
        "score": score,
        "score_label": score_label(score),
        "blockers": blockers,
        "groups": groups,
        "actions": actions,
        "diff": diff_view,
        "total": len(own),
        "external_total": len(external),
        "has_external": bool(external),
        "notes": page_notes(run.raw.get("url"), run.raw.get("final_url")),
    }


def result_from_run(storage: Storage, run: Run) -> ScanResult:
    """Собирает ScanResult из сохранённого прогона."""
    result = ScanResult(
        url=run.raw.get("url", ""),
        final_url=run.raw.get("final_url"),
        title=run.raw.get("title"),
        archetype=run.raw.get("archetype", {}),
        duration_ms=run.duration_ms,
        pages_scanned=run.pages_scanned,
    )
    result.findings = storage.findings_as_models(run.id)
    return result


__all__ = [
    "BLOCKER_RULE",
    "EXTERNAL_TITLE",
    "SCHEDULE_LABELS",
    "SCHEDULE_OPTIONS",
    "SEVERITY_GROUPS",
    "SEVERITY_LABELS",
    "build_report_view",
    "problem_view",
    "result_from_run",
]
