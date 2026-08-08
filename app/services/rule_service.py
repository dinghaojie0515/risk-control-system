"""规则 CRUD 与删除方案 B。"""

from __future__ import annotations

from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.models import RiskRule, RuleHit
from app.services.rule_engine import validate_condition_fields


def list_rules(db: Session, severity: Optional[str] = None) -> list[dict[str, Any]]:
    q = db.query(RiskRule).order_by(RiskRule.priority.desc(), RiskRule.id.asc())
    if severity:
        q = q.filter(RiskRule.severity == severity)
    return [_to_dict(r) for r in q.all()]


def get_rule(rule_id: int, db: Session) -> dict[str, Any]:
    r = db.query(RiskRule).filter(RiskRule.id == rule_id).first()
    if not r:
        raise HTTPException(status_code=404, detail="规则不存在")
    return _to_dict(r)


def create_rule(data: dict[str, Any], db: Session) -> dict[str, Any]:
    severity = data.get("severity") or "gray"
    if severity not in ("red", "black", "gray"):
        raise HTTPException(status_code=400, detail="severity 须为 red/black/gray")
    cond = data.get("condition_json") or {}
    bad = validate_condition_fields(cond)
    if bad:
        raise HTTPException(status_code=400, detail=f"非法特征字段: {bad}")
    stop = data.get("stop_on_hit")
    if stop is None:
        stop = severity in ("red", "black")
    row = RiskRule(
        rule_code=data["rule_code"],
        rule_name=data["rule_name"],
        rule_status=data.get("rule_status") or "enabled",
        priority=int(data.get("priority") or 0),
        score=int(data.get("score") or 10),
        condition_json=cond,
        description=data.get("description") or "",
        severity=severity,
        stop_on_hit=bool(stop),
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="rule_code 已存在") from None
    db.refresh(row)
    return _to_dict(row)


def update_rule(rule_id: int, data: dict[str, Any], db: Session) -> dict[str, Any]:
    row = db.query(RiskRule).filter(RiskRule.id == rule_id).first()
    if not row:
        raise HTTPException(status_code=404, detail="规则不存在")
    if "condition_json" in data and data["condition_json"] is not None:
        bad = validate_condition_fields(data["condition_json"])
        if bad:
            raise HTTPException(status_code=400, detail=f"非法特征字段: {bad}")
        row.condition_json = data["condition_json"]
    for key in (
        "rule_name",
        "rule_status",
        "priority",
        "score",
        "description",
        "severity",
        "stop_on_hit",
    ):
        if key in data and data[key] is not None:
            setattr(row, key, data[key])
    db.commit()
    db.refresh(row)
    return _to_dict(row)


def toggle_status(rule_id: int, rule_status: str, db: Session) -> dict[str, Any]:
    if rule_status not in ("enabled", "disabled"):
        raise HTTPException(status_code=400, detail="rule_status 须为 enabled/disabled")
    return update_rule(rule_id, {"rule_status": rule_status}, db)


def delete_rules(rule_ids: list[int], db: Session) -> dict[str, Any]:
    """方案 B：有命中记录则仅禁用；无命中才物理删除。"""
    disabled = []
    deleted = []
    blocked = []
    for rid in rule_ids:
        row = db.query(RiskRule).filter(RiskRule.id == rid).first()
        if not row:
            continue
        hits = db.query(RuleHit).filter(RuleHit.rule_id == rid).count()
        if hits > 0 or (row.hit_count or 0) > 0:
            row.rule_status = "disabled"
            disabled.append(rid)
            blocked.append({"rule_id": rid, "reason": "已有命中，仅禁用"})
        else:
            db.delete(row)
            deleted.append(rid)
    db.commit()
    return {"deleted": deleted, "disabled": disabled, "blocked": blocked}


def _to_dict(r: RiskRule) -> dict[str, Any]:
    return {
        "id": r.id,
        "rule_code": r.rule_code,
        "rule_name": r.rule_name,
        "rule_status": r.rule_status,
        "priority": r.priority,
        "score": r.score,
        "condition_json": r.condition_json,
        "description": r.description,
        "severity": r.severity,
        "hit_count": r.hit_count,
        "stop_on_hit": r.stop_on_hit,
        "created_at": r.created_at.isoformat() if r.created_at else None,
        "updated_at": r.updated_at.isoformat() if r.updated_at else None,
    }
