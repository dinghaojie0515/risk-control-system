"""案件列表、详情、审核。"""

from __future__ import annotations

from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session, joinedload

from app.models.models import RiskAssessment, RiskCase, ReviewLog, RuleHit


def list_cases(
    db: Session,
    status: Optional[str] = None,
    risk_level: Optional[str] = None,
    limit: int = 50,
) -> list[dict[str, Any]]:
    q = (
        db.query(RiskCase)
        .options(joinedload(RiskCase.assessment).joinedload(RiskAssessment.event))
        .order_by(RiskCase.created_at.desc())
    )
    if status == "todo":
        q = q.filter(RiskCase.case_status.in_(["pending", "reviewing"]))
    elif status:
        q = q.filter(RiskCase.case_status == status)
    rows = q.limit(limit).all()
    out = []
    for c in rows:
        a = c.assessment
        if risk_level and (not a or a.risk_level != risk_level):
            continue
        out.append(
            {
                "case_id": c.id,
                "case_status": c.case_status,
                "user_id": c.user_id,
                "order_id": c.order_id,
                "reviewer_id": c.reviewer_id,
                "review_result": c.review_result,
                "risk_level": a.risk_level if a else None,
                "risk_score": a.risk_score if a else None,
                "decision": a.decision if a else None,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
        )
    return out


def get_case_detail(case_id: int, db: Session) -> dict[str, Any]:
    case = (
        db.query(RiskCase)
        .options(
            joinedload(RiskCase.assessment)
            .joinedload(RiskAssessment.feature_snapshot),
            joinedload(RiskCase.assessment)
            .joinedload(RiskAssessment.rule_hits)
            .joinedload(RuleHit.rule),
            joinedload(RiskCase.assessment).joinedload(RiskAssessment.event),
            joinedload(RiskCase.review_logs),
        )
        .filter(RiskCase.id == case_id)
        .first()
    )
    if not case:
        raise HTTPException(status_code=404, detail="案件不存在")
    a = case.assessment
    hits = []
    if a:
        for h in a.rule_hits:
            hits.append(
                {
                    "rule_name": h.rule.rule_name if h.rule else "",
                    "rule_code": h.rule.rule_code if h.rule else "",
                    "hit_score": h.hit_score,
                    "hit_message": h.hit_message,
                    "severity": h.rule.severity if h.rule else None,
                }
            )
    logs = [
        {
            "id": lg.id,
            "operator_id": lg.operator_id,
            "action_type": lg.action_type,
            "action_remark": lg.action_remark,
            "created_at": lg.created_at.isoformat() if lg.created_at else None,
        }
        for lg in sorted(case.review_logs, key=lambda x: x.id)
    ]
    return {
        "case_id": case.id,
        "case_status": case.case_status,
        "user_id": case.user_id,
        "order_id": case.order_id,
        "reviewer_id": case.reviewer_id,
        "review_result": case.review_result,
        "created_at": case.created_at.isoformat() if case.created_at else None,
        "assessment": {
            "assessment_id": a.id if a else None,
            "risk_score": a.risk_score if a else None,
            "risk_level": a.risk_level if a else None,
            "decision": a.decision if a else None,
            "decision_source": a.decision_source if a else None,
            "source_id": a.event.source_id if a and a.event else None,
            "event_type": a.event.event_type if a and a.event else None,
        },
        "rule_hits": hits,
        "feature_snapshot": a.feature_snapshot.feature_json if a and a.feature_snapshot else {},
        "review_logs": logs,
    }


def review_case(
    case_id: int,
    review_result: str,
    review_remark: Optional[str],
    operator_id: str,
    db: Session,
) -> dict[str, Any]:
    if review_result not in ("approved", "rejected"):
        raise HTTPException(status_code=400, detail="review_result 须为 approved 或 rejected")
    case = db.query(RiskCase).filter(RiskCase.id == case_id).first()
    if not case:
        raise HTTPException(status_code=404, detail="案件不存在")
    if case.case_status in ("approved", "rejected", "resolved"):
        raise HTTPException(status_code=400, detail="终态案件禁止改结论")

    case.case_status = review_result
    case.review_result = review_result
    case.reviewer_id = operator_id
    action = "approve" if review_result == "approved" else "reject"
    db.add(
        ReviewLog(
            case_id=case.id,
            operator_id=operator_id,
            action_type=action,
            action_remark=review_remark,
        )
    )
    db.commit()
    return get_case_detail(case_id, db)
