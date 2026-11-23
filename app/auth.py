"""The signed-in user, as set by Azure Container Apps built-in authentication (Entra ID).

Built-in auth sits in front of the app: it sends anyone not signed in to Microsoft sign-in, and
adds x-ms-client-principal-* headers to every request that reaches this code. External requests
can't set those headers themselves, so they're trusted here. If they're missing, built-in auth
isn't in front (or is misconfigured), and the request is refused rather than served open.

x-ms-client-principal, when present, is base64 JSON:
  {"auth_typ": "...", "name_typ": "...", "role_typ": "...", "claims": [{"typ": "...", "val": "..."}]}
"""
import base64
import binascii
import json
import logging
from dataclasses import dataclass, field

from fastapi import Depends, HTTPException, Request

from app.settings import Settings, get_settings

log = logging.getLogger("hub.auth")

TENANT_CLAIMS = ("http://schemas.microsoft.com/identity/claims/tenantid", "tid")
ROLE_CLAIMS = ("roles", "http://schemas.microsoft.com/ws/2008/06/identity/claims/role")


@dataclass(frozen=True)
class User:
    name: str                      # usually the email / UPN
    id: str = ""                   # Entra object ID
    tenant: str = ""
    roles: frozenset[str] = field(default_factory=frozenset)
    has_claims: bool = False       # whether x-ms-client-principal came through

    @property
    def key(self) -> str:
        return self.name.lower()


def _decode_principal(raw: str) -> dict | None:
    try:
        return json.loads(base64.b64decode(raw + "=" * (-len(raw) % 4)))
    except (binascii.Error, ValueError, UnicodeDecodeError):
        return None


def user_from_headers(headers, settings: Settings) -> User | None:
    name = headers.get("x-ms-client-principal-name", "").strip()
    if not name:
        return None
    tenant, roles, has_claims = "", set(), False
    raw = headers.get("x-ms-client-principal", "")
    if raw:
        principal = _decode_principal(raw)
        if principal is None:
            log.warning("x-ms-client-principal could not be decoded")
        else:
            has_claims = True
            role_types = set(ROLE_CLAIMS) | ({principal["role_typ"]} if principal.get("role_typ") else set())
            for c in principal.get("claims") or []:
                typ, val = c.get("typ", ""), c.get("val", "")
                if typ in TENANT_CLAIMS and not tenant:
                    tenant = val
                elif typ in role_types:
                    roles.add(val)
    if settings.allowed_tenant_id and has_claims and tenant and tenant != settings.allowed_tenant_id:
        log.warning("refused user from tenant %s", tenant)
        return None
    return User(name=name, id=headers.get("x-ms-client-principal-id", ""), tenant=tenant,
                roles=frozenset(roles), has_claims=has_claims)


def current_user(request: Request, settings: Settings = Depends(get_settings)) -> User:
    user = user_from_headers(request.headers, settings)
    if user is None:
        raise HTTPException(status_code=401, detail="Sign-in required.")
    return user


def require_role(role: str):
    """Dependency for later platform routes, e.g. Depends(require_role("Reviewer"))."""
    def check(user: User = Depends(current_user)) -> User:
        if role not in user.roles:
            raise HTTPException(status_code=403, detail=f"Needs the {role} role.")
        return user
    return check
