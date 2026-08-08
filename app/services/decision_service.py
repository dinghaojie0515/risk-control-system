"""决策编排：红黑硬否决 → 灰区 → 必调 LLM → 出案。"""

from __future__ import annotations

from typing import Any

from sqlalchemy.orm import Session

from app.models.models import RiskRule
from app.services import rule_engine
from app.services.llm_client import call_gray_llm


def _cap_score(hits: list[dict[str, Any]]) -> int:
    return min(100, sum(int(h.get("score") or 0) for h in hits))


def _active_redline_summary(db: Session) -> list[dict[str, Any]]:
    rules = (
        db.query(RiskRule)
        .filter(RiskRule.rule_status == "enabled", RiskRule.severity == "red")
        .order_by(RiskRule.priority.desc())
        .all()
    )
    return [
        {"rule_code": r.rule_code, "rule_name": r.rule_name, "description": r.description}
        for r in rules
    ]


def decide(features: dict[str, Any], db: Session) -> dict[str, Any]:
    """
    返回决策结果（不写库）。
    """
    red_hits = rule_engine.match_red_black(features, db)
    if red_hits:
        score = max(_cap_score(red_hits), 80)
        reasons = [h["hit_message"] for h in red_hits]
        return {
            "decision": "reject",
            "risk_level": "high",
            "score": score,
            "reasons": reasons,
            "hit_rules": red_hits,
            "decision_source": "redline",
            "llm_result": None,
            "need_case": True,
            "gray_hits": [],
        }

    gray_hits = rule_engine.match_gray(features, db)
    score = _cap_score(gray_hits)

    if not gray_hits:
        return {
            "decision": "pass",
            "risk_level": "low",
            "score": score,
            "reasons": ["未命中规则"],
            "hit_rules": [],
            "decision_source": "auto_pass",
            "llm_result": None,
            "need_case": False,
            "gray_hits": [],
        }

    # 有灰区命中：必须调用 LLM
    redline_summary = _active_redline_summary(db)
    llm = call_gray_llm(features, gray_hits, redline_summary)

    if not llm.get("ok"):
        return {
            "decision": "manual_review",
            "risk_level": "high" if score >= 60 else "medium",
            "score": score,
            "reasons": llm.get("reasons") or ["LLM 不可用，降级人工复核"],
            "hit_rules": gray_hits,
            "decision_source": "llm_degraded",
            "llm_result": llm,
            "need_case": True,
            "gray_hits": gray_hits,
        }

    llm_decision = llm["decision"]
    reasons = [h["hit_message"] for h in gray_hits] + list(llm.get("reasons") or [])

    if llm_decision == "pass_suggest":
        risk_level = "low" if score < 40 else "medium"
        final = "pass"
        need_case = risk_level == "high"  # 通常 false
        # 灰区堆叠不得因分数自动 reject；仅 LLM 建议 pass
        return {
            "decision": final,
            "risk_level": risk_level,
            "score": score,
            "reasons": reasons,
            "hit_rules": gray_hits,
            "decision_source": "llm",
            "llm_result": llm,
            "need_case": need_case,
            "gray_hits": gray_hits,
        }

    if llm_decision == "reject_suggest":
        # 灰区不允许代码自动 reject；LLM 建议 reject → 仍进人工复核
        return {
            "decision": "manual_review",
            "risk_level": "high",
            "score": score,
            "reasons": reasons,
            "hit_rules": gray_hits,
            "decision_source": "llm",
            "llm_result": llm,
            "need_case": True,
            "gray_hits": gray_hits,
        }

    # review
    risk_level = "high" if score >= 60 else "medium"
    return {
        "decision": "manual_review",
        "risk_level": risk_level,
        "score": score,
        "reasons": reasons,
        "hit_rules": gray_hits,
        "decision_source": "llm",
        "llm_result": llm,
        "need_case": True,
        "gray_hits": gray_hits,
    }
