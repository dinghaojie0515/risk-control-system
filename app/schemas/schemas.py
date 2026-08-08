"""Pydantic 请求/响应模型。"""

from typing import Any, Optional

from pydantic import BaseModel, Field


class EventPayload(BaseModel):
    amount: Optional[float] = Field(default=None, ge=0)
    item_count: Optional[int] = Field(default=None, ge=1, le=999)
    discount: Optional[float] = Field(default=None, ge=0)
    payment_method: Optional[str] = None
    note: Optional[str] = None
    reason: Optional[str] = None
    logistics: Optional[str] = None
    is_cross_border: Optional[bool] = False
    address_text: Optional[str] = None
    ip: Optional[str] = None


class RiskCheckRequest(BaseModel):
    event_type: str
    source_id: str
    user_id: str
    order_id: Optional[str] = None
    payload: Optional[EventPayload] = None


class RuleHitItem(BaseModel):
    rule_name: str
    rule_code: str
    hit_score: int
    hit_message: str
    severity: Optional[str] = None


class RiskCheckResponse(BaseModel):
    assessment_id: int
    risk_score: int
    risk_level: str
    decision: str
    decision_source: Optional[str] = None
    rule_hits: list[RuleHitItem] = Field(default_factory=list)
    feature_snapshot: dict[str, Any] = Field(default_factory=dict)
    case_id: Optional[int] = None
    idempotent: bool = False
    llm_hint: Optional[str] = None


class RuleCreate(BaseModel):
    rule_code: str
    rule_name: str
    rule_status: str = "enabled"
    priority: int = 0
    score: int = 10
    condition_json: dict[str, Any]
    description: str = ""
    severity: str = "gray"
    stop_on_hit: bool = False


class RuleUpdate(BaseModel):
    rule_name: Optional[str] = None
    rule_status: Optional[str] = None
    priority: Optional[int] = None
    score: Optional[int] = None
    condition_json: Optional[dict[str, Any]] = None
    description: Optional[str] = None
    severity: Optional[str] = None
    stop_on_hit: Optional[bool] = None


class RuleStatusToggle(BaseModel):
    rule_status: str


class RuleDelete(BaseModel):
    rule_ids: list[int]


class CaseReview(BaseModel):
    case_id: int
    review_result: str
    review_remark: Optional[str] = None


class BlacklistCreate(BaseModel):
    blacklist_type: str
    blacklist_value: str
    remark: Optional[str] = None


class BlacklistDelete(BaseModel):
    blacklist_ids: list[int]
