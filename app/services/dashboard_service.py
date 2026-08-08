"""运营看板指标。"""

from __future__ import annotations

from datetime import datetime, timedelta
from typing import Any

from sqlalchemy import func
from sqlalchemy.orm import Session

from app.models.models import RiskAssessment, RiskEvent, RiskRule, RuleHit


def get_dashboard(db: Session) -> dict[str, Any]:
    event_count = db.query(RiskEvent).count()
    assessment_count = db.query(RiskAssessment).count()
    high_count = (
        db.query(RiskAssessment).filter(RiskAssessment.risk_level == "high").count()
    )
    high_ratio = round(high_count / assessment_count, 4) if assessment_count else 0.0

    # 黑名单类规则命中次数（BLACKLIST_*）
    bl_hit_count = (
        db.query(func.count(RuleHit.id))
        .join(RiskRule, RuleHit.rule_id == RiskRule.id)
        .filter(RiskRule.rule_code.like("BLACKLIST_%"))
        .scalar()
        or 0
    )

    # 规则命中排行
    top_rules = (
        db.query(
            RiskRule.rule_code,
            RiskRule.rule_name,
            RiskRule.severity,
            RiskRule.hit_count,
            func.count(RuleHit.id).label("hits"),
        )
        .outerjoin(RuleHit, RuleHit.rule_id == RiskRule.id)
        .group_by(RiskRule.id)
        .order_by(func.count(RuleHit.id).desc(), RiskRule.hit_count.desc())
        .limit(10)
        .all()
    )

    # 近 7 日事件趋势
    since = datetime.now() - timedelta(days=6)
    rows = (
        db.query(func.date(RiskEvent.created_at), func.count(RiskEvent.id))
        .filter(RiskEvent.created_at >= since)
        .group_by(func.date(RiskEvent.created_at))
        .order_by(func.date(RiskEvent.created_at))
        .all()
    )
    trend_map = {str(d): c for d, c in rows}
    trend = []
    for i in range(7):
        day = (since + timedelta(days=i)).date()
        key = str(day)
        trend.append({"date": key, "count": int(trend_map.get(key, 0))})

    return {
        "event_count": event_count,
        "assessment_count": assessment_count,
        "high_risk_count": high_count,
        "high_risk_ratio": high_ratio,
        "blacklist_hit_count": int(bl_hit_count),
        "top_rules": [
            {
                "rule_code": r.rule_code,
                "rule_name": r.rule_name,
                "severity": r.severity,
                "hit_count": r.hit_count,
                "recorded_hits": int(r.hits or 0),
            }
            for r in top_rules
        ],
        "event_trend_7d": trend,
    }
