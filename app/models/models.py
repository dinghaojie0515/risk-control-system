"""八张业务表 ORM（与 deploy/init/01_schema.sql 对齐）。"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Optional

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, String, UniqueConstraint, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base


class RiskEvent(Base):
    """风险事件 — 每次检查的原始入参。"""

    __tablename__ = "risk_events"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_type: Mapped[str] = mapped_column(String(32), nullable=False)
    source_id: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    user_id: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    order_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    event_payload_json: Mapped[Optional[dict[str, Any]]] = mapped_column(JSONB, nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    assessment: Mapped[Optional["RiskAssessment"]] = relationship(
        back_populates="event", uselist=False
    )


class RiskAssessment(Base):
    """风险评估 — 评分、等级、建议。"""

    __tablename__ = "risk_assessments"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    event_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("risk_events.id"), nullable=False, index=True
    )
    risk_score: Mapped[int] = mapped_column(Integer, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False)
    decision: Mapped[str] = mapped_column(String(16), nullable=False)
    assessment_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="completed", server_default="completed"
    )
    decision_source: Mapped[Optional[str]] = mapped_column(String(32), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    event: Mapped["RiskEvent"] = relationship(back_populates="assessment")
    feature_snapshot: Mapped[Optional["FeatureSnapshot"]] = relationship(
        back_populates="assessment", uselist=False
    )
    rule_hits: Mapped[list["RuleHit"]] = relationship(back_populates="assessment")
    risk_case: Mapped[Optional["RiskCase"]] = relationship(
        back_populates="assessment", uselist=False
    )


class FeatureSnapshot(Base):
    """特征快照 — 键值对 JSON。"""

    __tablename__ = "feature_snapshots"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assessment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("risk_assessments.id"), nullable=False, index=True
    )
    feature_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    assessment: Mapped["RiskAssessment"] = relationship(back_populates="feature_snapshot")


class RiskRule(Base):
    """风险规则 — 含 severity / hit_count / stop_on_hit。"""

    __tablename__ = "risk_rules"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    rule_code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    rule_name: Mapped[str] = mapped_column(String(128), nullable=False)
    rule_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="enabled", server_default="enabled"
    )
    priority: Mapped[int] = mapped_column(Integer, nullable=False, default=0, server_default="0")
    score: Mapped[int] = mapped_column(Integer, nullable=False, default=10, server_default="10")
    condition_json: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    description: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    severity: Mapped[str] = mapped_column(
        String(16), nullable=False, default="gray", server_default="gray", index=True
    )
    hit_count: Mapped[int] = mapped_column(
        Integer, nullable=False, default=0, server_default="0"
    )
    stop_on_hit: Mapped[bool] = mapped_column(
        Boolean, nullable=False, default=False, server_default="false"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )

    rule_hits: Mapped[list["RuleHit"]] = relationship(back_populates="rule")


class RuleHit(Base):
    """规则命中记录。"""

    __tablename__ = "rule_hits"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assessment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("risk_assessments.id"), nullable=False, index=True
    )
    rule_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("risk_rules.id"), nullable=False, index=True
    )
    hit_score: Mapped[int] = mapped_column(Integer, nullable=False)
    hit_message: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    assessment: Mapped["RiskAssessment"] = relationship(back_populates="rule_hits")
    rule: Mapped["RiskRule"] = relationship(back_populates="rule_hits")


class RiskCase(Base):
    """风险案件。"""

    __tablename__ = "risk_cases"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    assessment_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("risk_assessments.id"), nullable=False, unique=True
    )
    user_id: Mapped[str] = mapped_column(String(64), nullable=False)
    order_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    case_status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="pending", server_default="pending", index=True
    )
    reviewer_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    review_result: Mapped[Optional[str]] = mapped_column(String(16), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now(), onupdate=func.now()
    )

    assessment: Mapped["RiskAssessment"] = relationship(back_populates="risk_case")
    review_logs: Mapped[list["ReviewLog"]] = relationship(back_populates="case")


class Blacklist(Base):
    """黑名单。"""

    __tablename__ = "blacklists"
    __table_args__ = (
        UniqueConstraint("blacklist_type", "blacklist_value", name="ux_blacklists_type_value"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    blacklist_type: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    blacklist_value: Mapped[str] = mapped_column(String(256), nullable=False)
    remark: Mapped[Optional[str]] = mapped_column(String(256), nullable=True)
    status: Mapped[str] = mapped_column(
        String(16), nullable=False, default="active", server_default="active"
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )


class ReviewLog(Base):
    """审核日志。"""

    __tablename__ = "review_logs"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    case_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("risk_cases.id"), nullable=False, index=True
    )
    operator_id: Mapped[str] = mapped_column(String(64), nullable=False)
    action_type: Mapped[str] = mapped_column(String(32), nullable=False)
    action_remark: Mapped[Optional[str]] = mapped_column(String(512), nullable=True)
    created_at: Mapped[datetime] = mapped_column(
        DateTime, nullable=False, server_default=func.now()
    )

    case: Mapped["RiskCase"] = relationship(back_populates="review_logs")
