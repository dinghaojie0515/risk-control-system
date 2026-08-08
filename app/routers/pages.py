"""Jinja 页面路由。"""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Depends, Request
from fastapi.templating import Jinja2Templates
from sqlalchemy.orm import Session

from app import i18n_labels as L
from app.database import get_db
from app.deps import get_role
from app.services import (
    blacklist_service,
    case_service,
    dashboard_service,
    profile_service,
    rule_service,
)

router = APIRouter(tags=["pages"])
TEMPLATES_DIR = Path(__file__).resolve().parent.parent / "templates"
templates = Jinja2Templates(directory=str(TEMPLATES_DIR))
templates.env.globals.update(
    {
        "cn": L.cn,
        "L_SEVERITY": L.SEVERITY,
        "L_RISK": L.RISK_LEVEL,
        "L_DECISION": L.DECISION,
        "L_SOURCE": L.DECISION_SOURCE,
        "L_CASE": L.CASE_STATUS,
        "L_EVENT": L.EVENT_TYPE,
        "L_BL_TYPE": L.BLACKLIST_TYPE,
        "L_RULE_STATUS": L.RULE_STATUS,
        "L_BL_STATUS": L.BLACKLIST_STATUS,
        "L_ACTION": L.ACTION_TYPE,
        "L_FEATURE": L.FEATURE_CN,
    }
)


def _ctx(role: str, **extra):
    return {"role": role, **extra}


@router.get("/ui")
@router.get("/ui/")
def ui_home(request: Request, role: str = Depends(get_role)):
    return templates.TemplateResponse(request, "home.html", _ctx(role))


@router.get("/ui/check")
def ui_check(request: Request, role: str = Depends(get_role)):
    return templates.TemplateResponse(request, "check.html", _ctx(role))


@router.get("/ui/rules")
def ui_rules(request: Request, db: Session = Depends(get_db), role: str = Depends(get_role)):
    rules = rule_service.list_rules(db)
    return templates.TemplateResponse(request, "rules.html", _ctx(role, rules=rules))


@router.get("/ui/cases")
def ui_cases(
    request: Request,
    status: str | None = "todo",
    db: Session = Depends(get_db),
    role: str = Depends(get_role),
):
    cases = case_service.list_cases(db, status=status or None)
    return templates.TemplateResponse(
        request, "cases.html", _ctx(role, cases=cases, status=status or "")
    )


@router.get("/ui/cases/{case_id}")
def ui_case_detail(
    case_id: int,
    request: Request,
    db: Session = Depends(get_db),
    role: str = Depends(get_role),
):
    detail = case_service.get_case_detail(case_id, db)
    return templates.TemplateResponse(
        request, "case_detail.html", _ctx(role, case=detail)
    )


@router.get("/ui/blacklist")
def ui_blacklist(
    request: Request, db: Session = Depends(get_db), role: str = Depends(get_role)
):
    items = blacklist_service.list_blacklist(db)
    return templates.TemplateResponse(
        request, "blacklist.html", _ctx(role, items=items)
    )


@router.get("/ui/profile")
def ui_profile(
    request: Request,
    user_id: str = "",
    db: Session = Depends(get_db),
    role: str = Depends(get_role),
):
    profile = profile_service.get_user_profile(user_id, db) if user_id else None
    return templates.TemplateResponse(
        request, "profile.html", _ctx(role, profile=profile, user_id=user_id)
    )


@router.get("/ui/dashboard")
def ui_dashboard(
    request: Request, db: Session = Depends(get_db), role: str = Depends(get_role)
):
    data = dashboard_service.get_dashboard(db)
    return templates.TemplateResponse(
        request, "dashboard.html", _ctx(role, data=data)
    )
