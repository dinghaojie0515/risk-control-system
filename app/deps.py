"""请求依赖：角色解析与权限校验。"""

from typing import Optional

from fastapi import Header, HTTPException

ROLE_ADMIN = "admin"
ROLE_REVIEWER = "reviewer"
ROLE_VIEWER = "viewer"
VALID_ROLES = {ROLE_ADMIN, ROLE_REVIEWER, ROLE_VIEWER}


def get_role(x_role: Optional[str] = Header(default=ROLE_ADMIN, alias="X-Role")) -> str:
    role = (x_role or ROLE_ADMIN).strip().lower()
    if role not in VALID_ROLES:
        raise HTTPException(status_code=400, detail=f"无效角色: {role}")
    return role


def require_admin(x_role: Optional[str] = Header(default=ROLE_ADMIN, alias="X-Role")) -> str:
    r = (x_role or ROLE_ADMIN).strip().lower()
    if r not in VALID_ROLES:
        raise HTTPException(status_code=400, detail=f"无效角色: {r}")
    if r != ROLE_ADMIN:
        raise HTTPException(status_code=403, detail="仅风控管理员可执行此操作")
    return r


def require_reviewer(
    x_role: Optional[str] = Header(default=ROLE_ADMIN, alias="X-Role"),
) -> str:
    r = (x_role or ROLE_ADMIN).strip().lower()
    if r not in VALID_ROLES:
        raise HTTPException(status_code=400, detail=f"无效角色: {r}")
    if r != ROLE_REVIEWER:
        raise HTTPException(status_code=403, detail="仅风控审核员可审核案件，请切换角色")
    return r
