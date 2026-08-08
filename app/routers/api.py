"""JSON API：/api/risk/*"""

from __future__ import annotations

from typing import Optional

from fastapi import APIRouter, Depends, File, Header, UploadFile
from sqlalchemy.orm import Session

from app.database import get_db
from app.deps import get_role, require_admin, require_reviewer
from app.schemas.schemas import (
    BlacklistCreate,
    BlacklistDelete,
    CaseReview,
    RiskCheckRequest,
    RuleCreate,
    RuleDelete,
    RuleStatusToggle,
    RuleUpdate,
)
from app.services import (
    blacklist_service,
    case_service,
    dashboard_service,
    event_service,
    profile_service,
    rule_service,
)

router = APIRouter(prefix="/api/risk", tags=["risk"])


@router.post("/check")
def risk_check(
    body: RiskCheckRequest,
    db: Session = Depends(get_db),
    role: str = Depends(get_role),
):
    _ = role
    return event_service.check_risk(body.model_dump(), db)


@router.get("/rules")
def rules_list(
    severity: Optional[str] = None,
    db: Session = Depends(get_db),
    role: str = Depends(get_role),
):
    _ = role
    return rule_service.list_rules(db, severity=severity)


@router.get("/rules/{rule_id}")
def rules_get(rule_id: int, db: Session = Depends(get_db), role: str = Depends(get_role)):
    _ = role
    return rule_service.get_rule(rule_id, db)


@router.post("/rules")
def rules_create(
    body: RuleCreate,
    db: Session = Depends(get_db),
    role: str = Depends(require_admin),
):
    _ = role
    return rule_service.create_rule(body.model_dump(), db)


@router.put("/rules/{rule_id}")
def rules_update(
    rule_id: int,
    body: RuleUpdate,
    db: Session = Depends(get_db),
    role: str = Depends(require_admin),
):
    _ = role
    return rule_service.update_rule(rule_id, body.model_dump(exclude_none=True), db)


@router.patch("/rules/{rule_id}/status")
def rules_toggle(
    rule_id: int,
    body: RuleStatusToggle,
    db: Session = Depends(get_db),
    role: str = Depends(require_admin),
):
    _ = role
    return rule_service.toggle_status(rule_id, body.rule_status, db)


@router.post("/rules/delete")
def rules_delete(
    body: RuleDelete,
    db: Session = Depends(get_db),
    role: str = Depends(require_admin),
):
    _ = role
    return rule_service.delete_rules(body.rule_ids, db)


@router.get("/cases")
def cases_list(
    status: Optional[str] = None,
    risk_level: Optional[str] = None,
    db: Session = Depends(get_db),
    role: str = Depends(get_role),
):
    _ = role
    return case_service.list_cases(db, status=status, risk_level=risk_level)


@router.get("/cases/{case_id}")
def cases_detail(case_id: int, db: Session = Depends(get_db), role: str = Depends(get_role)):
    _ = role
    return case_service.get_case_detail(case_id, db)


@router.post("/cases/review")
def cases_review(
    body: CaseReview,
    db: Session = Depends(get_db),
    role: str = Depends(require_reviewer),
    x_operator: Optional[str] = Header(default="reviewer_demo", alias="X-Operator"),
):
    _ = role
    return case_service.review_case(
        body.case_id,
        body.review_result,
        body.review_remark,
        x_operator or "reviewer_demo",
        db,
    )


@router.get("/blacklist")
def blacklist_list(
    blacklist_type: Optional[str] = None,
    status: Optional[str] = None,
    db: Session = Depends(get_db),
    role: str = Depends(get_role),
):
    _ = role
    return blacklist_service.list_blacklist(db, blacklist_type=blacklist_type, status=status)


@router.post("/blacklist")
def blacklist_create(
    body: BlacklistCreate,
    db: Session = Depends(get_db),
    role: str = Depends(require_admin),
):
    _ = role
    return blacklist_service.create_blacklist(
        body.blacklist_type, body.blacklist_value, body.remark, db
    )


@router.post("/blacklist/delete")
def blacklist_delete(
    body: BlacklistDelete,
    db: Session = Depends(get_db),
    role: str = Depends(require_admin),
):
    _ = role
    return blacklist_service.delete_blacklist(body.blacklist_ids, db)


@router.post("/blacklist/import")
async def blacklist_import(
    file: UploadFile = File(...),
    db: Session = Depends(get_db),
    role: str = Depends(require_admin),
):
    _ = role
    content = (await file.read()).decode("utf-8", errors="ignore")
    return blacklist_service.import_csv(content, db)


@router.get("/users/{user_id}/profile")
def user_profile(user_id: str, db: Session = Depends(get_db), role: str = Depends(get_role)):
    _ = role
    return profile_service.get_user_profile(user_id, db)


@router.get("/dashboard")
def dashboard(db: Session = Depends(get_db), role: str = Depends(get_role)):
    _ = role
    return dashboard_service.get_dashboard(db)
