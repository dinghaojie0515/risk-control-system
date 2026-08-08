"""特征计算 — 27 个特征（用户/订单/地址）。"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlalchemy import distinct, func
from sqlalchemy.orm import Session

from app.models.models import Blacklist, RiskAssessment, RiskEvent

FEATURE_REGISTRY = {
    "registration_days",
    "history_order_count",
    "refund_rate",
    "complaint_count",
    "address_count",
    "device_change_count",
    "history_high_risk_count",
    "blacklist_hit",
    "ip_blacklist_hit",
    "bound_phone_count",
    "last_active_days_ago",
    "order_amount",
    "order_item_count",
    "address_matches_history",
    "order_hour",
    "payment_method",
    "discount_ratio",
    "order_note_length",
    "is_promotion_period",
    "logistics_method",
    "is_cross_border",
    "address_match_score",
    "address_user_count",
    "address_change_count",
    "address_history_risk_count",
    "gps_address_deviation",
    "address_blacklist_hit",
}

MOCK_FEATURES = {"bound_phone_count", "gps_address_deviation"}


def _payload(payload: Optional[dict]) -> dict:
    return payload or {}


def compute_all_features(
    user_id: str,
    order_id: Optional[str],
    event_type: str,
    payload: Optional[dict],
    db: Session,
) -> dict[str, Any]:
    defaults_used: list[str] = []
    p = _payload(payload)
    features: dict[str, Any] = {}

    features.update(_user_features(user_id, p, db, defaults_used))
    features.update(_order_features(user_id, order_id, p, db, defaults_used))
    features.update(_address_features(user_id, p, db, defaults_used))

    features["_meta"] = {
        "defaults_used": defaults_used,
        "mock_features": sorted(MOCK_FEATURES),
    }
    return features


def _user_features(user_id: str, p: dict, db: Session, defaults_used: list[str]) -> dict:
    f: dict[str, Any] = {}
    first = (
        db.query(RiskEvent)
        .filter(RiskEvent.user_id == user_id)
        .order_by(RiskEvent.created_at.asc())
        .first()
    )
    f["registration_days"] = (datetime.now() - first.created_at).days if first else 0

    f["history_order_count"] = (
        db.query(RiskEvent)
        .filter(
            RiskEvent.user_id == user_id,
            RiskEvent.event_type.in_(["order_create", "order_pay"]),
        )
        .count()
    )

    refund_count = (
        db.query(RiskEvent)
        .filter(RiskEvent.user_id == user_id, RiskEvent.event_type == "after_sale_apply")
        .count()
    )
    f["refund_rate"] = (
        round(refund_count / f["history_order_count"], 2) if f["history_order_count"] else 0.0
    )

    f["complaint_count"] = (
        db.query(RiskEvent)
        .filter(RiskEvent.user_id == user_id, RiskEvent.event_type == "logistics_complaint")
        .count()
    )

    # 地址数量：优先 payload 历史 address_text
    addr_rows = (
        db.query(RiskEvent.event_payload_json)
        .filter(RiskEvent.user_id == user_id, RiskEvent.event_payload_json.isnot(None))
        .all()
    )
    addrs = set()
    for (pj,) in addr_rows:
        if isinstance(pj, dict) and pj.get("address_text"):
            addrs.add(str(pj["address_text"]).strip())
    if addrs:
        f["address_count"] = len(addrs)
    else:
        f["address_count"] = (
            db.query(func.count(distinct(RiskEvent.order_id)))
            .filter(RiskEvent.user_id == user_id, RiskEvent.order_id.isnot(None))
            .scalar()
            or 0
        )

    f["device_change_count"] = (
        db.query(func.count(distinct(RiskEvent.source_id)))
        .filter(RiskEvent.user_id == user_id)
        .scalar()
        or 0
    )

    f["history_high_risk_count"] = (
        db.query(RiskAssessment)
        .join(RiskEvent, RiskAssessment.event_id == RiskEvent.id)
        .filter(RiskEvent.user_id == user_id, RiskAssessment.risk_level == "high")
        .count()
    )

    bl = (
        db.query(Blacklist)
        .filter(
            Blacklist.blacklist_type == "user_id",
            Blacklist.blacklist_value == user_id,
            Blacklist.status == "active",
        )
        .first()
    )
    f["blacklist_hit"] = bl is not None

    ip = (p.get("ip") or "").strip()
    if ip:
        ip_bl = (
            db.query(Blacklist)
            .filter(
                Blacklist.blacklist_type == "ip_address",
                Blacklist.blacklist_value == ip,
                Blacklist.status == "active",
            )
            .first()
        )
        f["ip_blacklist_hit"] = ip_bl is not None
    else:
        f["ip_blacklist_hit"] = False
        defaults_used.append("ip_blacklist_hit")

    f["bound_phone_count"] = 1  # mock

    last = (
        db.query(RiskEvent)
        .filter(RiskEvent.user_id == user_id)
        .order_by(RiskEvent.created_at.desc())
        .first()
    )
    f["last_active_days_ago"] = (datetime.now() - last.created_at).days if last else 999
    return f


def _order_features(
    user_id: str, order_id: Optional[str], p: dict, db: Session, defaults_used: list[str]
) -> dict:
    f: dict[str, Any] = {}
    if p.get("amount") is not None:
        f["order_amount"] = float(p["amount"])
    else:
        f["order_amount"] = 1000.0
        defaults_used.append("order_amount")

    if p.get("item_count") is not None:
        f["order_item_count"] = int(p["item_count"])
    else:
        f["order_item_count"] = 1
        defaults_used.append("order_item_count")

    cur_addr = (p.get("address_text") or "").strip()
    if cur_addr:
        hist = set()
        rows = (
            db.query(RiskEvent.event_payload_json)
            .filter(RiskEvent.user_id == user_id, RiskEvent.event_payload_json.isnot(None))
            .all()
        )
        for (pj,) in rows:
            if isinstance(pj, dict) and pj.get("address_text"):
                hist.add(str(pj["address_text"]).strip())
        f["address_matches_history"] = (not hist) or (cur_addr in hist)
    else:
        distinct_orders = (
            db.query(func.count(distinct(RiskEvent.order_id)))
            .filter(RiskEvent.user_id == user_id, RiskEvent.order_id.isnot(None))
            .scalar()
            or 0
        )
        f["address_matches_history"] = distinct_orders <= 5
        defaults_used.append("address_matches_history")

    f["order_hour"] = datetime.now().hour
    f["payment_method"] = p.get("payment_method") or "alipay"
    if p.get("payment_method") is None:
        defaults_used.append("payment_method")

    discount = float(p.get("discount") or 0)
    f["discount_ratio"] = round(discount / f["order_amount"], 2) if f["order_amount"] > 0 else 0.0

    note = p.get("note") or p.get("reason") or ""
    f["order_note_length"] = len(str(note))
    f["is_promotion_period"] = datetime.now().month in (6, 11, 12)
    f["logistics_method"] = p.get("logistics") or "express"
    f["is_cross_border"] = bool(p.get("is_cross_border", False))
    return f


def _address_features(user_id: str, p: dict, db: Session, defaults_used: list[str]) -> dict:
    f: dict[str, Any] = {}
    cur_addr = (p.get("address_text") or "").strip()

    if cur_addr:
        f["address_match_score"] = 0.9
    else:
        f["address_match_score"] = 0.85
        defaults_used.append("address_match_score")

    if cur_addr:
        # 同址用户数：payload 含相同 address_text 的不同 user
        cnt = 0
        rows = db.query(RiskEvent.user_id, RiskEvent.event_payload_json).all()
        users = set()
        for uid, pj in rows:
            if isinstance(pj, dict) and str(pj.get("address_text") or "").strip() == cur_addr:
                users.add(uid)
        users.add(user_id)
        f["address_user_count"] = len(users)
    else:
        f["address_user_count"] = 1
        defaults_used.append("address_user_count")

    f["address_change_count"] = (
        db.query(func.count(distinct(RiskEvent.order_id)))
        .filter(RiskEvent.user_id == user_id, RiskEvent.order_id.isnot(None))
        .scalar()
        or 0
    )

    # 地址历史高风险：简化为同 user 高风险次数代理
    f["address_history_risk_count"] = (
        db.query(RiskAssessment)
        .join(RiskEvent, RiskAssessment.event_id == RiskEvent.id)
        .filter(RiskEvent.user_id == user_id, RiskAssessment.risk_level == "high")
        .count()
    )

    f["gps_address_deviation"] = 5.0  # mock

    if cur_addr:
        kws = (
            db.query(Blacklist)
            .filter(
                Blacklist.blacklist_type == "address_keyword",
                Blacklist.status == "active",
            )
            .all()
        )
        f["address_blacklist_hit"] = any(
            kw.blacklist_value and kw.blacklist_value in cur_addr for kw in kws
        )
    else:
        f["address_blacklist_hit"] = False

    return f
