"""用户风险画像。"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session, joinedload

from app.models.models import RiskAssessment, RiskCase, RiskEvent, RuleHit


def get_user_profile(user_id: str, db: Session) -> dict[str, Any]:
    events = (
        db.query(RiskEvent)
        .options(joinedload(RiskEvent.assessment))
        .filter(RiskEvent.user_id == user_id)
        .order_by(RiskEvent.created_at.desc())
        .limit(50)
        .all()
    )
    assessments = [e.assessment for e in events if e.assessment]
    high = sum(1 for a in assessments if a.risk_level == "high")
    reject = sum(1 for a in assessments if a.decision == "reject")
    cases = (
        db.query(RiskCase)
        .filter(RiskCase.user_id == user_id)
        .order_by(RiskCase.created_at.desc())
        .limit(20)
        .all()
    )

    # 最近命中规则
    recent_hits = []
    for a in assessments[:10]:
        hits = (
            db.query(RuleHit)
            .options(joinedload(RuleHit.rule))
            .filter(RuleHit.assessment_id == a.id)
            .all()
        )
        for h in hits:
            recent_hits.append(
                {
                    "assessment_id": a.id,
                    "rule_code": h.rule.rule_code if h.rule else "",
                    "rule_name": h.rule.rule_name if h.rule else "",
                    "hit_score": h.hit_score,
                }
            )

    return {
        "user_id": user_id,
        "event_count": len(events),
        "assessment_count": len(assessments),
        "high_risk_count": high,
        "reject_count": reject,
        "case_count": len(cases),
        "recent_events": [
            {
                "source_id": e.source_id,
                "event_type": e.event_type,
                "order_id": e.order_id,
                "created_at": e.created_at.isoformat() if e.created_at else None,
                "decision": e.assessment.decision if e.assessment else None,
                "risk_level": e.assessment.risk_level if e.assessment else None,
                "risk_score": e.assessment.risk_score if e.assessment else None,
            }
            for e in events
        ],
        "recent_cases": [
            {
                "case_id": c.id,
                "case_status": c.case_status,
                "review_result": c.review_result,
                "created_at": c.created_at.isoformat() if c.created_at else None,
            }
            for c in cases
        ],
        "recent_hits": recent_hits[:30],
    }
