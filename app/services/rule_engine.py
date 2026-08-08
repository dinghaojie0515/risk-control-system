"""规则引擎：JSON 条件 + 红黑/灰分层匹配。"""

from __future__ import annotations

import json
from typing import Any

from sqlalchemy.orm import Session

from app.models.models import RiskRule
from app.services.feature_service import FEATURE_REGISTRY


def evaluate_condition(condition: dict, features: dict[str, Any]) -> bool:
    if not condition:
        return False
    if "and" in condition:
        return all(evaluate_condition(c, features) for c in condition["and"])
    if "or" in condition:
        return any(evaluate_condition(c, features) for c in condition["or"])

    field = condition.get("field")
    op = condition.get("op")
    target = condition.get("value")
    if field not in FEATURE_REGISTRY:
        return False
    actual = features.get(field)
    if actual is None:
        return False

    if op == ">":
        return actual > target
    if op == "<":
        return actual < target
    if op == ">=":
        return actual >= target
    if op == "<=":
        return actual <= target
    if op == "==":
        return actual == target
    if op == "!=":
        return actual != target
    if op == "in":
        return actual in target
    return False


def _normalize_condition(condition: Any) -> dict:
    if isinstance(condition, str):
        return json.loads(condition)
    return condition or {}


def _hit_dict(rule: RiskRule) -> dict[str, Any]:
    return {
        "rule_id": rule.id,
        "rule_code": rule.rule_code,
        "rule_name": rule.rule_name,
        "score": rule.score,
        "severity": rule.severity,
        "hit_message": rule.description or f"命中规则: {rule.rule_name}",
        "stop_on_hit": bool(rule.stop_on_hit),
    }


def match_red_black(features: dict[str, Any], db: Session) -> list[dict[str, Any]]:
    rules = (
        db.query(RiskRule)
        .filter(
            RiskRule.rule_status == "enabled",
            RiskRule.severity.in_(["red", "black"]),
        )
        .order_by(RiskRule.priority.desc())
        .all()
    )
    hits: list[dict[str, Any]] = []
    for rule in rules:
        try:
            cond = _normalize_condition(rule.condition_json)
            if evaluate_condition(cond, features):
                hits.append(_hit_dict(rule))
                rule.hit_count = (rule.hit_count or 0) + 1
                if rule.stop_on_hit or True:
                    # 红黑线默认命中即停（设计默认 stop_on_hit true for red）
                    break
        except Exception:
            continue
    return hits


def match_gray(features: dict[str, Any], db: Session) -> list[dict[str, Any]]:
    rules = (
        db.query(RiskRule)
        .filter(RiskRule.rule_status == "enabled", RiskRule.severity == "gray")
        .order_by(RiskRule.priority.desc())
        .all()
    )
    hits: list[dict[str, Any]] = []
    for rule in rules:
        try:
            cond = _normalize_condition(rule.condition_json)
            if evaluate_condition(cond, features):
                hits.append(_hit_dict(rule))
                rule.hit_count = (rule.hit_count or 0) + 1
        except Exception:
            continue
    return hits


def validate_condition_fields(condition: dict) -> list[str]:
    """返回非法 field 列表。"""
    bad: list[str] = []

    def walk(node: dict):
        if "and" in node:
            for c in node["and"]:
                walk(c)
            return
        if "or" in node:
            for c in node["or"]:
                walk(c)
            return
        field = node.get("field")
        if field and field not in FEATURE_REGISTRY:
            bad.append(field)

    walk(condition)
    return bad
