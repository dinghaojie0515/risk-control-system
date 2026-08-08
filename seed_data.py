"""种子数据：≥24 条规则 + 演示黑名单。可重复执行（按 rule_code upsert）。"""

from __future__ import annotations

import sys

from app.database import SessionLocal
from app.models.models import Blacklist, RiskRule

RULES: list[dict] = [
    # —— 红/黑线 ——
    {
        "rule_code": "BLACKLIST_USER",
        "rule_name": "用户黑名单命中",
        "severity": "red",
        "priority": 1000,
        "score": 100,
        "stop_on_hit": True,
        "condition_json": {"field": "blacklist_hit", "op": "==", "value": True},
        "description": "用户在黑名单中，一票否决",
    },
    {
        "rule_code": "BLACKLIST_ADDRESS",
        "rule_name": "地址关键词黑名单",
        "severity": "red",
        "priority": 990,
        "score": 100,
        "stop_on_hit": True,
        "condition_json": {"field": "address_blacklist_hit", "op": "==", "value": True},
        "description": "收货地址命中关键词黑名单",
    },
    {
        "rule_code": "BLACKLIST_IP",
        "rule_name": "IP 黑名单命中",
        "severity": "red",
        "priority": 980,
        "score": 100,
        "stop_on_hit": True,
        "condition_json": {"field": "ip_blacklist_hit", "op": "==", "value": True},
        "description": "请求 IP 在黑名单中",
    },
    {
        "rule_code": "RED_HUGE_AMOUNT",
        "rule_name": "超大额订单红线",
        "severity": "red",
        "priority": 900,
        "score": 90,
        "stop_on_hit": True,
        "condition_json": {"field": "order_amount", "op": ">", "value": 50000},
        "description": "单笔金额超过 5 万",
    },
    {
        "rule_code": "RED_HIGH_HISTORY",
        "rule_name": "历史高风险过多",
        "severity": "black",
        "priority": 850,
        "score": 85,
        "stop_on_hit": True,
        "condition_json": {"field": "history_high_risk_count", "op": ">=", "value": 5},
        "description": "历史高风险次数过多",
    },
    {
        "rule_code": "RED_ADDR_MULTI_USER",
        "rule_name": "同址多用户红线",
        "severity": "red",
        "priority": 840,
        "score": 80,
        "stop_on_hit": True,
        "condition_json": {"field": "address_user_count", "op": ">=", "value": 8},
        "description": "同一地址关联过多用户",
    },
    # —— or / in 演示 ——
    {
        "rule_code": "GRAY_OR_DEMO",
        "rule_name": "灰区 or 演示（夜间+高折扣）",
        "severity": "gray",
        "priority": 500,
        "score": 25,
        "stop_on_hit": False,
        "condition_json": {
            "or": [
                {"field": "order_hour", "op": "<", "value": 6},
                {"field": "discount_ratio", "op": ">", "value": 0.5},
            ]
        },
        "description": "演示 or：凌晨或高折扣",
    },
    {
        "rule_code": "GRAY_IN_DEMO",
        "rule_name": "灰区 in 演示（支付方式）",
        "severity": "gray",
        "priority": 490,
        "score": 20,
        "stop_on_hit": False,
        "condition_json": {
            "field": "payment_method",
            "op": "in",
            "value": ["cod", "other"],
        },
        "description": "演示 in：货到付款/其他支付",
    },
    # —— 其余灰区 ——
    {
        "rule_code": "GRAY_NEW_USER",
        "rule_name": "新客偏大额",
        "severity": "gray",
        "priority": 400,
        "score": 15,
        "condition_json": {
            "and": [
                {"field": "registration_days", "op": "<", "value": 3},
                {"field": "order_amount", "op": ">", "value": 5000},
            ]
        },
        "description": "注册不足 3 天且金额偏高",
    },
    {
        "rule_code": "GRAY_HIGH_REFUND",
        "rule_name": "高退款率",
        "severity": "gray",
        "priority": 395,
        "score": 30,
        "condition_json": {"field": "refund_rate", "op": ">", "value": 0.4},
        "description": "退款率偏高",
    },
    {
        "rule_code": "GRAY_COMPLAINT",
        "rule_name": "投诉偏多",
        "severity": "gray",
        "priority": 390,
        "score": 25,
        "condition_json": {"field": "complaint_count", "op": ">=", "value": 2},
        "description": "物流投诉次数偏多",
    },
    {
        "rule_code": "GRAY_ADDR_CHANGE",
        "rule_name": "地址变更频繁",
        "severity": "gray",
        "priority": 385,
        "score": 20,
        "condition_json": {"field": "address_change_count", "op": ">", "value": 10},
        "description": "历史订单地址变更过多",
    },
    {
        "rule_code": "GRAY_DEVICE_CHANGE",
        "rule_name": "设备切换频繁",
        "severity": "gray",
        "priority": 380,
        "score": 15,
        "condition_json": {"field": "device_change_count", "op": ">", "value": 20},
        "description": "设备/来源切换频繁（代理）",
    },
    {
        "rule_code": "GRAY_HIGH_AMOUNT",
        "rule_name": "较高金额",
        "severity": "gray",
        "priority": 375,
        "score": 20,
        "condition_json": {"field": "order_amount", "op": ">", "value": 8000},
        "description": "金额较高进入灰区",
    },
    {
        "rule_code": "GRAY_MANY_ITEMS",
        "rule_name": "商品件数偏多",
        "severity": "gray",
        "priority": 370,
        "score": 15,
        "condition_json": {"field": "order_item_count", "op": ">", "value": 20},
        "description": "单笔件数过多",
    },
    {
        "rule_code": "GRAY_ADDR_MISMATCH",
        "rule_name": "地址与历史不符",
        "severity": "gray",
        "priority": 365,
        "score": 20,
        "condition_json": {"field": "address_matches_history", "op": "==", "value": False},
        "description": "当前地址不在历史地址中",
    },
    {
        "rule_code": "GRAY_NIGHT_ORDER",
        "rule_name": "深夜下单",
        "severity": "gray",
        "priority": 360,
        "score": 10,
        "condition_json": {"field": "order_hour", "op": ">=", "value": 23},
        "description": "23 点后下单灰区观察",
    },
    {
        "rule_code": "GRAY_LONG_NOTE",
        "rule_name": "备注过长",
        "severity": "gray",
        "priority": 355,
        "score": 10,
        "condition_json": {"field": "order_note_length", "op": ">", "value": 80},
        "description": "订单备注异常长",
    },
    {
        "rule_code": "GRAY_INACTIVE",
        "rule_name": "长期未活跃",
        "severity": "gray",
        "priority": 350,
        "score": 15,
        "condition_json": {"field": "last_active_days_ago", "op": ">", "value": 180},
        "description": "长期未活跃突然下单",
    },
    {
        "rule_code": "GRAY_CROSS_BORDER",
        "rule_name": "跨境订单",
        "severity": "gray",
        "priority": 345,
        "score": 15,
        "condition_json": {"field": "is_cross_border", "op": "==", "value": True},
        "description": "跨境订单灰区关注",
    },
    {
        "rule_code": "GRAY_LOW_ADDR_SCORE",
        "rule_name": "地址匹配分偏低",
        "severity": "gray",
        "priority": 340,
        "score": 15,
        "condition_json": {"field": "address_match_score", "op": "<", "value": 0.5},
        "description": "地址匹配分低",
    },
    {
        "rule_code": "GRAY_ADDR_RISK_HIST",
        "rule_name": "地址历史风险",
        "severity": "gray",
        "priority": 335,
        "score": 20,
        "condition_json": {"field": "address_history_risk_count", "op": ">=", "value": 2},
        "description": "地址侧历史风险偏高",
    },
    {
        "rule_code": "GRAY_GPS_DEV",
        "rule_name": "GPS 偏差较大",
        "severity": "gray",
        "priority": 330,
        "score": 15,
        "condition_json": {"field": "gps_address_deviation", "op": ">", "value": 50},
        "description": "GPS 与地址偏差（mock 特征）",
    },
    {
        "rule_code": "GRAY_FEW_ORDERS_HIGH_AMT",
        "rule_name": "新客大额（and）",
        "severity": "gray",
        "priority": 325,
        "score": 25,
        "condition_json": {
            "and": [
                {"field": "history_order_count", "op": "<", "value": 2},
                {"field": "order_amount", "op": ">", "value": 3000},
            ]
        },
        "description": "演示 and：订单少且金额高",
    },
    {
        "rule_code": "GRAY_PROMO",
        "rule_name": "大促期间",
        "severity": "gray",
        "priority": 320,
        "score": 5,
        "condition_json": {"field": "is_promotion_period", "op": "==", "value": True},
        "description": "大促期间略提权观察",
    },
    {
        "rule_code": "GRAY_ADDR_USERS",
        "rule_name": "同址用户偏多",
        "severity": "gray",
        "priority": 315,
        "score": 20,
        "condition_json": {"field": "address_user_count", "op": ">=", "value": 3},
        "description": "同址用户数偏多（灰）",
    },
]

BLACKLISTS = [
    {"blacklist_type": "user_id", "blacklist_value": "bad_user_001", "remark": "种子黑名单用户"},
    {
        "blacklist_type": "address_keyword",
        "blacklist_value": "虚假仓库",
        "remark": "种子地址关键词",
    },
    {"blacklist_type": "ip_address", "blacklist_value": "203.0.113.66", "remark": "种子 IP 黑名单"},
]


def upsert_rules(db) -> int:
    n = 0
    for item in RULES:
        row = db.query(RiskRule).filter(RiskRule.rule_code == item["rule_code"]).first()
        if row:
            for k, v in item.items():
                if k != "rule_code":
                    setattr(row, k, v)
            row.rule_status = "enabled"
        else:
            payload = dict(item)
            payload.setdefault("stop_on_hit", payload["severity"] != "gray")
            db.add(RiskRule(rule_status="enabled", hit_count=0, **payload))
        n += 1
    return n


def upsert_blacklists(db) -> int:
    n = 0
    for item in BLACKLISTS:
        exists = (
            db.query(Blacklist)
            .filter(
                Blacklist.blacklist_type == item["blacklist_type"],
                Blacklist.blacklist_value == item["blacklist_value"],
            )
            .first()
        )
        if not exists:
            db.add(Blacklist(status="active", **item))
            n += 1
    return n


def main() -> int:
    db = SessionLocal()
    try:
        rn = upsert_rules(db)
        bn = upsert_blacklists(db)
        db.commit()
        total = db.query(RiskRule).count()
        print(f"rules upserted={rn}, total_rules={total}, blacklists_added={bn}")
        if total < 24:
            print("WARNING: rules < 24", file=sys.stderr)
            return 1
        return 0
    finally:
        db.close()


if __name__ == "__main__":
    raise SystemExit(main())
