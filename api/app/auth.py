"""Auth0: the API accepts Auth0 access tokens (RS256, JWKS) when AUTH0_DOMAIN and AUTH0_AUDIENCE are
set. Without them auth is off (local dev, tests), like before Auth0 was added."""
from __future__ import annotations

import logging
from dataclasses import dataclass, field
from functools import lru_cache

import jwt
from fastapi import Depends, HTTPException, Request

log = logging.getLogger("rodi.auth")
NAME_CLAIM = "https://rodi.vision/name"  # added by an Auth0 Post-Login Action (README)


@dataclass
class User:
    sub: str
    name: str | None = None
    permissions: list[str] = field(default_factory=list)


LOCAL = User(sub="local", name=None, permissions=["*"])


@lru_cache(maxsize=4)
def jwks_client(domain: str) -> jwt.PyJWKClient:
    return jwt.PyJWKClient(f"https://{domain}/.well-known/jwks.json", cache_keys=True)


def _unauthorized(msg: str = "Sesión no válida o caducada: vuelve a entrar.") -> HTTPException:
    return HTTPException(401, msg, headers={"WWW-Authenticate": "Bearer"})


def _describe(token: str, st) -> str:
    """Public, non-secret token facts to debug a rejection (never the token itself)."""
    try:
        head = jwt.get_unverified_header(token)
    except jwt.PyJWTError:
        return "not a JWT"
    if head.get("alg") == "dir" or "enc" in head:
        return "encrypted token: the SPA did not request the API audience (VITE_AUTH0_AUDIENCE)"
    try:
        c = jwt.decode(token, options={"verify_signature": False})
    except jwt.PyJWTError:
        return f"alg={head.get('alg')} undecodable"
    return (f"alg={head.get('alg')} aud={c.get('aud')} iss={c.get('iss')} "
            f"| expected aud={st.auth0_audience} iss=https://{st.auth0_domain}/")


def current_user(request: Request) -> User:
    st = request.app.state.settings
    if not (st.auth0_domain and st.auth0_audience):
        return LOCAL
    header = request.headers.get("authorization", "")
    if not header.lower().startswith("bearer "):
        raise _unauthorized("Inicia sesión para continuar.")
    token = header[7:].strip()
    try:
        key = jwks_client(st.auth0_domain).get_signing_key_from_jwt(token).key
        claims = jwt.decode(token, key, algorithms=["RS256"], audience=st.auth0_audience,
                            issuer=f"https://{st.auth0_domain}/", options={"require": ["exp", "sub"]})
    except jwt.PyJWKClientConnectionError:
        raise HTTPException(503, "No se puede comprobar la sesión ahora mismo: repite en un momento.") from None
    except jwt.PyJWTError as e:
        log.warning("token rejected: %s: %s | %s", type(e).__name__, e, _describe(token, st))
        raise _unauthorized() from None
    user = User(sub=claims["sub"], name=claims.get(NAME_CLAIM) or claims.get("email"),
                permissions=list(claims.get("permissions") or []))
    request.state.user = user
    return user


def require_dashboard(request: Request, user: User = Depends(current_user)) -> User:
    perm = request.app.state.settings.auth0_dashboard_permission
    if perm and "*" not in user.permissions and perm not in user.permissions:
        raise HTTPException(403, "Solo para el jefe de taller.")
    return user
