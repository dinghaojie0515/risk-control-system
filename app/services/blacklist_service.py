"""黑名单维护。"""

from __future__ import annotations

import csv
import io
from typing import Any, Optional

from fastapi import HTTPException
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.models.models import Blacklist

ALLOWED_TYPES = {"user_id", "address_keyword", "ip_address", "device_id"}


def list_blacklist(
    db: Session, blacklist_type: Optional[str] = None, status: Optional[str] = None
) -> list[dict[str, Any]]:
    q = db.query(Blacklist).order_by(Blacklist.id.desc())
    if blacklist_type:
        q = q.filter(Blacklist.blacklist_type == blacklist_type)
    if status:
        q = q.filter(Blacklist.status == status)
    return [
        {
            "id": b.id,
            "blacklist_type": b.blacklist_type,
            "blacklist_value": b.blacklist_value,
            "remark": b.remark,
            "status": b.status,
            "created_at": b.created_at.isoformat() if b.created_at else None,
        }
        for b in q.all()
    ]


def create_blacklist(
    blacklist_type: str, blacklist_value: str, remark: Optional[str], db: Session
) -> dict[str, Any]:
    if blacklist_type not in ALLOWED_TYPES:
        raise HTTPException(status_code=400, detail="非法 blacklist_type")
    value = (blacklist_value or "").strip()
    if not value:
        raise HTTPException(status_code=400, detail="blacklist_value 不能为空")
    row = Blacklist(
        blacklist_type=blacklist_type,
        blacklist_value=value,
        remark=remark,
        status="active",
    )
    db.add(row)
    try:
        db.commit()
    except IntegrityError:
        db.rollback()
        raise HTTPException(status_code=400, detail="该名单已存在") from None
    db.refresh(row)
    return {
        "id": row.id,
        "blacklist_type": row.blacklist_type,
        "blacklist_value": row.blacklist_value,
        "remark": row.remark,
        "status": row.status,
    }


def delete_blacklist(ids: list[int], db: Session) -> dict[str, Any]:
    rows = db.query(Blacklist).filter(Blacklist.id.in_(ids)).all()
    for r in rows:
        db.delete(r)
    db.commit()
    return {"deleted": len(rows)}


def import_csv(content: str, db: Session) -> dict[str, Any]:
    reader = csv.DictReader(io.StringIO(content))
    created = 0
    skipped = 0
    for row in reader:
        t = (row.get("blacklist_type") or row.get("type") or "").strip()
        v = (row.get("blacklist_value") or row.get("value") or "").strip()
        remark = (row.get("remark") or "").strip() or None
        if not t or not v or t not in ALLOWED_TYPES:
            skipped += 1
            continue
        exists = (
            db.query(Blacklist)
            .filter(Blacklist.blacklist_type == t, Blacklist.blacklist_value == v)
            .first()
        )
        if exists:
            skipped += 1
            continue
        db.add(Blacklist(blacklist_type=t, blacklist_value=v, remark=remark, status="active"))
        created += 1
    db.commit()
    return {"created": created, "skipped": skipped}
