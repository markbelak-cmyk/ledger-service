from dataclasses import dataclass
from fastapi import Header, HTTPException


@dataclass(frozen=True)
class RequestContext:
    tenant_id: str
    user_id: str


def get_request_context(
    x_tenant_id: str | None = Header(default=None),
    x_user_id: str | None = Header(default=None),
) -> RequestContext:
    if not x_tenant_id or not x_user_id:
        raise HTTPException(status_code=401, detail="Missing tenant or user headers")
    return RequestContext(tenant_id=x_tenant_id, user_id=x_user_id)
