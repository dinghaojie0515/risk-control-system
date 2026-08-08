"""前端展示用中文标签（枚举值 → 文案）。"""

SEVERITY = {"red": "红线", "black": "黑线", "gray": "灰区"}
RISK_LEVEL = {"high": "高", "medium": "中", "low": "低"}
DECISION = {"pass": "放行", "reject": "拒绝", "manual_review": "人工复核"}
DECISION_SOURCE = {
    "redline": "红黑线否决",
    "auto_pass": "自动放行",
    "llm": "大模型审议",
    "llm_degraded": "模型降级·转人工",
    "code": "规则引擎",
}
CASE_STATUS = {
    "pending": "待审核",
    "reviewing": "审核中",
    "approved": "已通过",
    "rejected": "已拒绝",
    "resolved": "已结案",
    "todo": "待办",
}
EVENT_TYPE = {
    "order_create": "下单",
    "order_pay": "支付",
    "after_sale_apply": "售后申请",
    "logistics_complaint": "物流投诉",
}
BLACKLIST_TYPE = {
    "user_id": "用户编号",
    "address_keyword": "地址关键词",
    "ip_address": "IP 地址",
    "device_id": "设备编号（预留）",
}
RULE_STATUS = {"enabled": "启用", "disabled": "停用"}
BLACKLIST_STATUS = {"active": "生效", "inactive": "停用"}
ACTION_TYPE = {"approve": "通过", "reject": "拒绝", "comment": "备注"}
FEATURE_CN = {
    "registration_days": "注册天数",
    "history_order_count": "历史订单数",
    "refund_rate": "退款率",
    "complaint_count": "投诉次数",
    "address_count": "地址数量",
    "device_change_count": "设备切换次数",
    "history_high_risk_count": "历史高风险次数",
    "blacklist_hit": "用户黑名单命中",
    "ip_blacklist_hit": "IP 黑名单命中",
    "bound_phone_count": "绑定手机数",
    "last_active_days_ago": "距上次活跃天数",
    "order_amount": "订单金额",
    "order_item_count": "商品件数",
    "address_matches_history": "地址与历史一致",
    "order_hour": "下单小时",
    "payment_method": "支付方式",
    "discount_ratio": "折扣比例",
    "order_note_length": "备注长度",
    "is_promotion_period": "是否大促期",
    "logistics_method": "物流方式",
    "is_cross_border": "是否跨境",
    "address_match_score": "地址匹配分",
    "address_user_count": "同址用户数",
    "address_change_count": "地址变更次数",
    "address_history_risk_count": "地址历史风险",
    "gps_address_deviation": "定位偏差",
    "address_blacklist_hit": "地址黑名单命中",
}


def cn(mapping: dict, key, default: str | None = None) -> str:
    if key is None or key == "":
        return default or "—"
    return mapping.get(key, default if default is not None else str(key))
