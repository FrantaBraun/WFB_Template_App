# Part of the With FBraun project template.
# Author: František Braun <frantisek.braun95@gmail.com>
# Freely available as a template for building custom applications.

from uuid import UUID

import httpx
from fastapi import Depends, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.models.user import User
from app.security.jwt import bearer_scheme, get_current_user_claims
from app.services.auth_client import auth_client

# The application group our API key belongs to - fixed for the life of the
# process, so it is asked for once.
_application_group_id: str | None = None


async def get_current_user(
    claims: dict = Depends(get_current_user_claims),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Resolve the local User row for a verified JWT's sub claim, creating it
    on first sight. Uses INSERT ... ON CONFLICT DO NOTHING rather than a naive
    check-then-insert, since two near-simultaneous first requests from the
    same brand-new user (e.g. /me firing right after /login) can otherwise
    race the auth_sub uniqueness constraint."""
    auth_sub = UUID(claims["sub"])

    result = await db.execute(select(User).where(User.auth_sub == auth_sub))
    user = result.scalar_one_or_none()
    if user is not None:
        return user

    await db.execute(
        pg_insert(User).values(auth_sub=auth_sub).on_conflict_do_nothing(index_elements=[User.auth_sub])
    )
    await db.commit()

    result = await db.execute(select(User).where(User.auth_sub == auth_sub))
    return result.scalar_one()


async def sync_admin_flag(
    access_token: str, user: User, application_group_id: str, db: AsyncSession
) -> User:
    """Copy the user's role in this application's group into the local
    is_admin flag. The role is the only source of truth: any role but ADMIN
    clears the flag, also one set by hand in the database. Upstream failures
    are raised as httpx errors."""
    attributes = await auth_client.get_group_attributes(
        access_token=access_token, group_id=application_group_id
    )
    is_admin = attributes.get("role") == "ADMIN"
    if user.is_admin != is_admin:
        user.is_admin = is_admin
        await db.commit()
        await db.refresh(user)
    return user


async def confirm_admin_role(access_token: str, user: User, db: AsyncSession) -> None:
    """Re-read an administrator's role from the auth service, so taking the
    role away works on the very next admin request. When the role cannot be
    read the request is refused, never let through on the stored flag."""
    global _application_group_id
    unavailable = HTTPException(status_code=503, detail="Cannot verify admin access right now")

    try:
        if _application_group_id is None:
            _application_group_id = (await auth_client.get_group_info())["id"]
    except httpx.HTTPError as exc:
        # Any refusal here is about our API key, not about the caller.
        raise unavailable from exc

    try:
        await sync_admin_flag(access_token, user, _application_group_id, db)
    except httpx.HTTPStatusError as exc:
        if exc.response.status_code == 401:
            # The session ended upstream: the frontend refreshes or signs out.
            raise HTTPException(status_code=401, detail="Invalid or expired token") from exc
        if exc.response.status_code == 403:
            raise HTTPException(status_code=403, detail="Admin access required") from exc
        raise unavailable from exc
    except httpx.RequestError as exc:
        raise unavailable from exc


async def require_admin(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> User:
    """Gate for admin-only routes - builds on get_current_user so it drops in
    anywhere that dependency is used. The stored is_admin flag only says who
    might be an administrator: before letting them in, their role is read from
    the auth service again. A user without the flag is refused without asking;
    a newly granted role reaches the flag on their next GET /api/auth/me."""
    if current_user.is_admin:
        await confirm_admin_role(credentials.credentials, current_user, db)
    if not current_user.is_admin:
        raise HTTPException(status_code=403, detail="Admin access required")
    return current_user
