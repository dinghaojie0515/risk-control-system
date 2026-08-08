"""事件接入：校验、净化、幂等、事务编排。"""

from __future__ import annotations

import re
from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy.orm import Session

from app.models.models import (
    FeatureSnapshot,
    RiskAssessment,
    RiskCase,
    RiskEvent,
    RuleHit,
)
from app.services.decision_service import decide
from app.services.feature_service import compute_all_features

ALLOWED_EVENT_TYPES = {
    "order_create",
    "order_pay",
    "after_sale_apply",
    "logistics_complaint",
}
SAFE_ID_RE = re.compile(r"^[A-Za-z0-9_\-]{1,64}$")
PAYMENT_WHITELIST = {"alipay", "wechat", "credit_card", "cod", "other"}


def _strip_controls(text: str, max_len: int = 200) -> str:
    cleaned = "".join(ch for ch in text if ch >= " " or ch in "\t\n")
    return cleaned.strip()[:max_len]


def sanitize_payload(payload: Optional[dict[str, Any]]) -> dict[str, Any]:
    if not payload:
        return {}
    out: dict[str, Any] = {}
    if payload.get("amount") is not None:
        amount = float(payload["amount"])
        if amount < 0 or amount > 1_000_000:
            raise HTTPException(status_code=400, detail="amount 超出范围")
        out["amount"] = amount
    if payload.get("item_count") is not None:
        n = int(payload["item_count"])
        if n < 1 or n > 999:
            raise HTTPException(status_code=400, detail="item_count 超出范围")
        out["item_count"] = n
    if payload.get("discount") is not None:
        d = float(payload["discount"])
        if d < 0:
            raise HTTPException(status_code=400, detail="discount 不能为负")
        out["discount"] = d
    if out.get("amount") is not None and out.get("discount") is not None:
        if out["discount"] > out["amount"]:
            raise HTTPException(status_code=400, detail="discount 不能大于 amount")
    if payload.get("payment_method"):
        pm = str(payload["payment_method"]).strip().lower()
        if pm not in PAYMENT_WHITELIST:
            raise HTTPException(status_code=400, detail=f"payment_method 非法: {pm}")
        out["payment_method"] = pm
    for key in ("note", "reason", "address_text"):
        if payload.get(key) is not None:
            out[key] = _strip_controls(str(payload[key]), 200)
    if payload.get("logistics") is not None:
        out["logistics"] = _strip_controls(str(payload["logistics"]), 32)
    if payload.get("is_cross_border") is not None:
        out["is_cross_border"] = bool(payload["is_cross_border"])
    if payload.get("ip") is not None:
        ip = str(payload["ip"]).strip()
        if len(ip) > 64:
            raise HTTPException(status_code=400, detail="ip 过长")
        out["ip"] = ip
    return out


def _validate_ids(event_type: str, source_id: str, user_id: str, order_id: Optional[str]):
    if event_type not in ALLOWED_EVENT_TYPES:
        raise HTTPException(status_code=400, detail=f"非法 event_type: {event_type}")
    for name, val in (("source_id", source_id), ("user_id", user_id)):
        if not val or not SAFE_ID_RE.match(val):
            raise HTTPException(status_code=400, detail=f"{name} 格式非法")
    if order_id is not None and order_id != "" and not SAFE_ID_RE.match(order_id):
        raise HTTPException(status_code=400, detail="order_id 格式非法")


def _public_features(features: dict[str, Any]) -> dict[str, Any]:
    return {k: v for k, v in features.items() if k != "_meta"}


def _build_response(
    assessment: RiskAssessment,
    hit_items: list[dict[str, Any]],
    features: dict[str, Any],
    case_id: Optional[int],
    idempotent: bool,
    llm_hint: Optional[str] = None,
) -> dict[str, Any]:
    return {
        "assessment_id": assessment.id,
        "risk_score": assessment.risk_score,
        "risk_level": assessment.risk_level,
        "decision": assessment.decision,
        "decision_source": assessment.decision_source,
        "rule_hits": hit_items,
        "feature_snapshot": features,
        "case_id": case_id,
        "idempotent": idempotent,
        "llm_hint": llm_hint,
    }


def check_risk(req: dict[str, Any], db: Session) -> dict[str, Any]:
    event_type = req["event_type"]
    source_id = req["source_id"]
    user_id = req["user_id"]
    order_id = req.get("order_id")
    payload_raw = req.get("payload") or {}
    if hasattr(payload_raw, "model_dump"):
        payload_raw = payload_raw.model_dump(exclude_none=True)

    _validate_ids(event_type, source_id, user_id, order_id)
    payload = sanitize_payload(payload_raw)

    existing = db.query(RiskEvent).filter(RiskEvent.source_id == source_id).first()
    if existing and existing.assessment:
        a = existing.assessment
        hit_items = []
        for h in a.rule_hits:
            hit_items.append(
                {
                    "rule_name": h.rule.rule_name if h.rule else "",
                    "rule_code": h.rule.rule_code if h.rule else "",
                    "hit_score": h.hit_score,
                    "hit_message": h.hit_message or "",
                    "severity": h.rule.severity if h.rule else None,
                }
            )
        snap = a.feature_snapshot.feature_json if a.feature_snapshot else {}
        case_id = a.risk_case.id if a.risk_case else None
        return _build_response(a, hit_items, snap, case_id, True)

    event = RiskEvent(
        event_type=event_type,
        source_id=source_id,
        user_id=user_id,
        order_id=order_id or None,
        event_payload_json=payload,
    )
    db.add(event)
    db.flush()

    features = compute_all_features(user_id, order_id, event_type, payload, db)
    result = decide(features, db)

    assessment = RiskAssessment(
        event_id=event.id,
        risk_score=int(result["score"]),
        risk_level=result["risk_level"],
        decision=result["decision"],
        assessment_status="completed",
        decision_source=result.get("decision_source"),
    )
    db.add(assessment)
    db.flush()

    db.add(
        FeatureSnapshot(
            assessment_id=assessment.id,
            feature_json=_public_features(features),
        )
    )

    hit_items: list[dict[str, Any]] = []
    for h in result.get("hit_rules") or []:
        db.add(
            RuleHit(
                assessment_id=assessment.id,
                rule_id=h["rule_id"],
                hit_score=int(h["score"]),
                hit_message=h.get("hit_message"),
            )
        )
        hit_items.append(
            {
                "rule_name": h.get("rule_name") or "",
                "rule_code": h.get("rule_code") or "",
                "hit_score": int(h["score"]),
                "hit_message": h.get("hit_message") or "",
                "severity": h.get("severity"),
            }
        )

    case_id = None
    need_case = result.get("need_case") or result["decision"] in ("reject", "manual_review")
    if need_case or result["risk_level"] == "high":
        case = RiskCase(
            assessment_id=assessment.id,
            user_id=user_id,
            order_id=order_id,
            case_status="pending",
        )
        db.add(case)
        db.flush()
        case_id = case.id

    db.commit()
    db.refresh(assessment)

    llm = result.get("llm_result") or {}
    llm_hint = None
    if llm:
        reasons = llm.get("reasons") or []
        llm_hint = "; ".join(str(x) for x in reasons[:5]) if reasons else llm.get("error")

    return _build_response(
        assessment,
        hit_items,
        _public_features(features),
        case_id,
        False,
        llm_hint,
    )
