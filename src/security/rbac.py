"""
RBAC for the api/ routes -- gates hitl endpoints by role.

Honest limitation, stated plainly rather than glossed over: this
assumes an upstream authentication layer that does NOT exist in this
project. There is no login system, no session, no verified identity --
require_role() trusts a bare X-Role header, which anyone can set to
whatever they want. This is authorization waiting for authentication;
it is NOT access control against an adversary. Fine for local
development and for demonstrating the dependency-injection pattern
FastAPI routes would use once real auth exists; do not deploy this
as-is and consider it secure.
"""
from enum import Enum

from fastapi import Header, HTTPException


class Role(Enum):
    VIEWER = "viewer"
    REVIEWER = "reviewer"
    ADMIN = "admin"


_ROLE_HIERARCHY = {Role.VIEWER: 0, Role.REVIEWER: 1, Role.ADMIN: 2}


def require_role(minimum: Role):
    async def dependency(x_role: str | None = Header(default=None)) -> Role:
        if x_role is None:
            raise HTTPException(status_code=401, detail="missing X-Role header")
        try:
            role = Role(x_role)
        except ValueError:
            raise HTTPException(status_code=403, detail=f"unknown role: {x_role!r}")
        if _ROLE_HIERARCHY[role] < _ROLE_HIERARCHY[minimum]:
            raise HTTPException(
                status_code=403,
                detail=f"role {role.value!r} insufficient, need at least {minimum.value!r}",
            )
        return role
    return dependency
