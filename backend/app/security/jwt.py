# Part of the With FBraun project template.
# Author: František Braun <frantisek.braun95@gmail.com>
# Freely available as a template for building custom applications.

import asyncio
import logging

import jwt
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer

from app.config import get_settings
from app.services.auth_client import AuthClient, auth_client

logger = logging.getLogger(__name__)

bearer_scheme = HTTPBearer()

_public_key: str | None = None
_public_key_lock = asyncio.Lock()


async def get_public_key(client: AuthClient | None = None) -> str:
    """Fetch the auth service's RS256 public key once and cache it in-process.

    Deliberately not functools.lru_cache: that caches the coroutine object of
    an async def, not its awaited result, so a second call would try to
    re-await an already-consumed coroutine. A plain module-level variable
    guarded by a lock is the correct async equivalent of "fetch once, cache
    forever".
    """
    global _public_key
    if _public_key is None:
        async with _public_key_lock:
            if _public_key is None:
                _public_key = await (client or auth_client).get_public_key()
    return _public_key


def require_app_ids() -> None:
    """Refuse to start without AUTH_APP_IDS: the backend could not tell its own
    tokens from another application's (it would reject them all)."""
    if not get_settings().auth_app_ids:
        raise RuntimeError(
            "AUTH_APP_IDS is not configured - set it in backend/.env to a JSON list with this "
            'application\'s id on the auth service, e.g. AUTH_APP_IDS=["<application id>"].'
        )


async def get_current_user_claims(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:
    """Verify the bearer token locally against the cached public key - no
    round-trip to the auth service on every request.

    A valid signature only says the auth service issued the token, not that it
    issued it to us: every application's tokens are signed with the same key.
    So the `azp` claim must name one of our application ids
    (Settings.auth_app_ids); a token without it is refused too."""
    public_key = await get_public_key()
    try:
        claims = jwt.decode(credentials.credentials, public_key, algorithms=["RS256"])
    except jwt.PyJWTError as exc:
        raise HTTPException(status_code=401, detail="Invalid or expired token") from exc

    azp = claims.get("azp")
    if azp not in [str(app_id) for app_id in get_settings().auth_app_ids]:
        # Logged with the id found, so a wrong AUTH_APP_IDS is easy to spot.
        logger.warning("Refused a token not issued to this application (azp=%r)", azp)
        raise HTTPException(status_code=401, detail="Token issued to another application")
    return claims
