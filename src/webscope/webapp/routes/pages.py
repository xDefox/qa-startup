"""HTML-страницы: главная, отчёт, история, настройки."""

from __future__ import annotations

from fastapi import APIRouter, BackgroundTasks, Depends, Form, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse

from ..deps import get_current_user, get_site_or_404, index_cards, scan_limit_response, trigger
from ..forms import auth_fields
from ..report_files import DOWNLOAD_FORMATS, default_report_stem, human_date
from ..services.site_service import (
    create_organization,
    get_organization,
    get_organizations,
)
from ..services.site_service import (
    create_site as create_site_service,
)
from ..services.site_service import (
    delete_site as delete_site_service,
)
from ..services.site_service import (
    update_site as update_site_service,
)
from ..state import AppState, get_state
from ..urls import normalize_url
from ..views import SCHEDULE_LABELS, SCHEDULE_OPTIONS, apply_free_limit, build_report_view

router = APIRouter()


@router.get("/landing", response_class=HTMLResponse)
def landing(request: Request, state: AppState = Depends(get_state)):
    """Возможности: публичная страница с подробным описанием проверок."""
    return _page(state, request, "landing.html", {})


@router.get("/", response_class=HTMLResponse)
def index(request: Request, state: AppState = Depends(get_state)):
    """Главная: публичный лендинг с быстрой проверкой адреса."""
    return _page(state, request, "index.html", {"error": None})


@router.get("/scan/oneshot", response_class=HTMLResponse)
def scan_oneshot(request: Request, state: AppState = Depends(get_state)):
    """Страница разовой проверки — требует авторизацию."""
    user = get_current_user(request)
    orgs = get_organizations(state.storage, owner_id=user["id"])
    return _page(state, request, "oneshot.html", {"organizations": orgs})


def _page(state: AppState, request: Request, template: str, context: dict, **kwargs):
    """Отрисовка шаблона с ленивым импортом Jinja2Templates только для типов."""
    return state.templates.TemplateResponse(request, template, context, **kwargs)


@router.get("/scan", response_class=HTMLResponse)
def scan_page(request: Request, state: AppState = Depends(get_state)):
    """Страница быстрой проверки: только URL, без регистрации."""
    return _page(state, request, "scan.html", {"error": None})


@router.post("/sites")
def create_site(
    request: Request,
    background_tasks: BackgroundTasks,
    state: AppState = Depends(get_state),
    url: str = Form(...),
    email: str = Form(""),
    telegram_chat: str = Form(""),
    schedule: str = Form("off"),
    auth_enabled: str = Form(""),
    auth_kind: str = Form("basic"),
    auth_login: str = Form(""),
    auth_password: str = Form(""),
    auth_login_url: str = Form(""),
    organization_id: int = Form(0),
):
    user = get_current_user(request)
    limited = scan_limit_response(state, request)
    if limited is not None:
        return limited

    try:
        normalized = normalize_url(url)
    except ValueError as exc:
        return _page(
            state,
            request,
            "scan.html",
            {
                "error": str(exc),
                "sites": index_cards(state, user["id"]),
            },
            status_code=400,
        )

    if auth_enabled and not auth_login.strip():
        return _page(
            state,
            request,
            "scan.html",
            {
                "error": "Включена авторизация, но не указан логин.",
                "sites": index_cards(state, user["id"]),
            },
            status_code=400,
        )

    org = get_organization(state.storage, organization_id, owner_id=user["id"])
    if org is None:
        existing = get_organizations(state.storage, owner_id=user["id"])
        if existing:
            org = existing[0]
        else:
            org = create_organization(
                state.storage,
                name="Личный кабинет",
                owner_email=user["email"],
                owner_id=user["id"],
            )

    auth = auth_fields(
        enabled=auth_enabled,
        kind=auth_kind,
        login=auth_login,
        password=auth_password,
        login_url=auth_login_url,
    )
    try:
        site = create_site_service(
            state.storage,
            url=normalized,
            organization_id=org.id,
            owner_id=user["id"],
            email=email.strip() or None,
            telegram_chat=telegram_chat.strip() or None,
            schedule=schedule if schedule in SCHEDULE_LABELS else "off",
            auth_kind=auth.get("auth_kind"),
            auth_login=auth.get("auth_login"),
            auth_password=auth.get("auth_password"),
            auth_login_url=auth.get("auth_login_url"),
        )
    except ValueError as exc:
        return _page(
            state,
            request,
            "scan.html",
            {"error": str(exc), "sites": index_cards(state, user["id"])},
            status_code=400,
        )
    trigger(state, site, background_tasks)
    return RedirectResponse(url=f"/sites/{site.id}", status_code=303)


@router.get("/sites")
def sites_index():
    """Список сайтов живёт на главной; /sites — адрес после входа."""
    return RedirectResponse(url="/dashboard", status_code=303)


def _report_context(state: AppState, site, run, *, pending=None, last_error=None) -> dict:
    """Один контекст для страницы сайта и детального прогона."""
    runs = [item for item in state.storage.list_runs(site.id, limit=60) if item.status == "ok"]
    org = get_organization(state.storage, site.organization_id) if site.organization_id else None
    return {
        "site": site,
        "view": build_report_view(state.storage, run) if run else None,
        "run": run,
        "pending": pending,
        "last_error": last_error,
        "schedule_label": SCHEDULE_LABELS.get(site.schedule, site.schedule),
        "download_formats": DOWNLOAD_FORMATS,
        "download_default_name": default_report_stem(site, run) if run else None,
        "download_date": human_date(run.started_at) if run else None,
        "organization_name": org.name if org else None,
        "runs": runs,
        "current_run_id": run.id if run else None,
    }


def _is_free_access(storage, organization_id: int | None) -> bool:
    """Free-доступ: нет активной оплаченной подписки и нет активного пакета.

    Биллинг подключается постепенно: пока нет подписки/пакета — free.
    `organization_id=None` → free. Статус подписки `active`/`trial` + план не free → не free.
    """
    if not organization_id:
        return True
    sub = storage.get_organization_subscription(organization_id)
    paid = bool(
        sub
        and (sub.get("plan") or "").strip().lower() not in ("", "free")
        and (sub.get("status") or "").strip().lower() in ("active", "trial")
    )
    pkg = storage.get_active_package_for_org(organization_id)
    return not (paid or pkg)


@router.get("/sites/{site_id}", response_class=HTMLResponse)
def site_page(request: Request, site_id: int, state: AppState = Depends(get_state)):
    site = get_site_or_404(state, site_id, get_current_user(request)["id"])
    pending = state.storage.running_run(site.id)
    last = state.storage.latest_ok_run(site.id)
    newest = state.storage.latest_run(site.id)
    last_error = newest.error if newest and newest.status == "error" else None
    context = _report_context(state, site, last, pending=pending, last_error=last_error)
    # Free-заглушка: 5 находок + «осталось N, смените тариф»; оплаченным — полное.
    if context.get("view") is not None and _is_free_access(state.storage, site.organization_id):
        context["view"] = apply_free_limit(context["view"])
    return _page(state, request, "site.html", context)


@router.post("/sites/{site_id}/scan")
def rescan(request: Request, site_id: int, background_tasks: BackgroundTasks, state: AppState = Depends(get_state)):
    limited = scan_limit_response(state, request)
    if limited is not None:
        return limited
    site = get_site_or_404(state, site_id, get_current_user(request)["id"])
    trigger(state, site, background_tasks)
    return RedirectResponse(url=f"/sites/{site.id}", status_code=303)


@router.get("/sites/{site_id}/history", response_class=HTMLResponse)
def site_history(request: Request, site_id: int, state: AppState = Depends(get_state)):
    site = get_site_or_404(state, site_id, get_current_user(request)["id"])
    runs = [run for run in state.storage.list_runs(site.id, limit=60) if run.status == "ok"]
    counts = state.storage.severity_counts([run.id for run in runs])
    return _page(state, request, "history.html", {"site": site, "runs": runs, "counts": counts})


@router.get("/sites/{site_id}/runs/{run_id}", response_class=HTMLResponse)
def run_detail(request: Request, site_id: int, run_id: int, state: AppState = Depends(get_state)):
    """Детальный отчёт конкретного прогона."""
    site = get_site_or_404(state, site_id, get_current_user(request)["id"])
    run = state.storage.get_run(run_id)
    if not run or run.site_id != site.id:
        raise HTTPException(status_code=404, detail="Прогон не найден")
    context = _report_context(state, site, run)
    # та же Free-заглушка, что на основной странице отчёта
    if context.get("view") is not None and _is_free_access(state.storage, site.organization_id):
        context["view"] = apply_free_limit(context["view"])
    context["is_history"] = True
    return _page(state, request, "site.html", context)


@router.get("/sites/{site_id}/settings", response_class=HTMLResponse)
def site_settings(request: Request, site_id: int, state: AppState = Depends(get_state), saved: bool = False):
    user = get_current_user(request)
    site = get_site_or_404(state, site_id, user["id"])
    org = get_organization(state.storage, site.organization_id) if site.organization_id else None
    packages = state.storage.list_scan_packages(site.organization_id) if site.organization_id else []
    return _page(
        state,
        request,
        "settings.html",
        {
            "site": site,
            "organization_name": org.name if org else None,
            "organizations": get_organizations(state.storage, owner_id=user["id"]),
            "schedules": SCHEDULE_OPTIONS,
            "saved": saved,
            "packages": packages,
        },
    )


@router.post("/sites/{site_id}/settings")
def site_settings_save(
    request: Request,
    site_id: int,
    state: AppState = Depends(get_state),
    email: str = Form(""),
    telegram_chat: str = Form(""),
    schedule: str = Form("off"),
    auth_enabled: str = Form(""),
    auth_kind: str = Form("basic"),
    auth_login: str = Form(""),
    auth_password: str = Form(""),
    auth_login_url: str = Form(""),
    organization_id: int = Form(0),
    watchdog_enabled: str = Form(""),
    watchdog_triggers: list[str] = Form([]),
    watchdog_webhook_secret: str = Form(""),
    watchdog_save: str = Form(""),
):
    user = get_current_user(request)
    site = get_site_or_404(state, site_id, user["id"])
    # Сменить организацию можно только на свою; чужой id игнорируем.
    if get_organization(state.storage, organization_id, owner_id=user["id"]) is None:
        organization_id = site.organization_id
    schedule = schedule if schedule in SCHEDULE_LABELS else "off"
    update_site_service(
        state.storage,
        site_id=site.id,
        email=email.strip() or None,
        telegram_chat=telegram_chat.strip() or None,
        schedule=schedule,
        organization_id=organization_id,
        watchdog_enabled=bool(watchdog_enabled),
        watchdog_triggers=watchdog_triggers,
        watchdog_webhook_secret=watchdog_webhook_secret.strip() or None,
        **auth_fields(
            enabled=auth_enabled,
            kind=auth_kind,
            login=auth_login,
            password=auth_password,
            login_url=auth_login_url,
            previous_password=site.auth_password,
        ),
    )
    # расписание могло измениться — пересчитываем дату следующего запуска
    # по свежей строке из БД, а не по устаревшему объекту
    updated = state.storage.get_site(site.id)
    if updated is not None:
        state.monitor.schedule_next(updated)
    return RedirectResponse(url=f"/sites/{site.id}/settings?saved=1", status_code=303)


@router.post("/sites/{site_id}/delete")
def site_delete(request: Request, site_id: int, state: AppState = Depends(get_state)):
    site = get_site_or_404(state, site_id, get_current_user(request)["id"])
    if not delete_site_service(state.storage, site_id=site.id):
        raise HTTPException(status_code=404, detail="Сайт не найден")
    return RedirectResponse(url="/dashboard", status_code=303)
