# Part of the With FBraun project template.
# Author: František Braun <frantisek.braun95@gmail.com>
# Freely available as a template for building custom applications.

from typing import NoReturn
from urllib.parse import urlparse

import httpx
from fastapi import APIRouter, Depends, HTTPException, Response
from fastapi.security import HTTPAuthorizationCredentials

from app.api.auth.schemas import (
    ChangePasswordBody,
    GoogleExchangeRequest,
    LoginMfaRequest,
    LoginRequest,
    LogoutRequest,
    PasswordResetConfirmBody,
    PortalLinkRequest,
    PasswordResetRequestBody,
    RefreshRequest,
    RegisterRequest,
    UserDataUpdate,
    UserUpdate,
)
from app.api.deps import get_current_user
from app.config import get_settings
from app.models.user import User
from app.security.jwt import bearer_scheme, get_current_user_claims
from app.services.auth_client import auth_client
from sqlalchemy.ext.asyncio import AsyncSession
from app.database import get_db

router = APIRouter()


def _raise_for_response(response: httpx.Response) -> NoReturn:
    """Re-raises an upstream non-2xx httpx.Response as the equivalent
    HTTPException, forwarding its status code and JSON `detail` (or raw text
    if the body isn't valid JSON) so callers see the same error shape the
    auth service returned."""
    try:
        detail = response.json().get("detail", response.text)
    except ValueError:
        detail = response.text
    # A 429 (too many wrong passwords / second-factor codes) says how long to
    # wait in Retry-After; pass it on rather than swallowing it.
    retry_after = response.headers.get("Retry-After")
    raise HTTPException(
        status_code=response.status_code,
        detail=detail,
        headers={"Retry-After": retry_after} if retry_after else None,
    )

async def _check_admin(credentials: HTTPAuthorizationCredentials, current_user: User, application_group_id: str, db: AsyncSession) -> User:
    """Checks the upstream role for the current user and updates the local user row's is_admin flag if it differs from the upstream role. This ensures that the local user row's is_admin flag is always in sync with the upstream role, which is important for access control in the application. The function returns the updated current_user object."""

    if not application_group_id:
        # The role lives in the group attributes; without a group id there is
        # nothing to read (and nothing to sync), so the stored flag stands.
        return current_user

    try:
        group_attributes = await auth_client.get_group_attributes(
                access_token=credentials.credentials, group_id=application_group_id
            )
    except httpx.HTTPStatusError as exc:
        _raise_for_response(exc.response)

    # Update the local user row's is_admin flag if it differs from the upstream role.
    if current_user.is_admin != group_attributes.get("role", 'USER') == 'ADMIN':
        current_user.is_admin = group_attributes.get("role", 'USER') == 'ADMIN'
        await db.commit()
        await db.refresh(current_user)
    return current_user


@router.post("/register", status_code=201)
async def register(body: RegisterRequest) -> dict:
    """Proxies straight to the auth service's own /register - this app never
    stores credentials itself, only the resulting identity's sub claim once
    it first authenticates (see get_current_user)."""
    try:
        return await auth_client.register(**body.model_dump(exclude_none=True))
    except httpx.HTTPStatusError as exc:
        _raise_for_response(exc.response)


@router.post("/login")
async def login(body: LoginRequest) -> dict:
    """Proxies the upstream response as-is, so the frontend sees every outcome
    of the first sign-in step: tokens (200), a 403 `mfa_required` (the user has
    a second factor - `detail` carries the `mfa_token` and the `methods`; the
    frontend asks for a code and calls /login/mfa), a 403
    `auth_level_insufficient` (the application group demands a stronger
    sign-in), or a 403 consent_required, so it can redirect to our own
    /consent page."""
    response = await auth_client.login(identifier=body.identifier, password=body.password)
    if response.status_code == 200:
        return response.json()
    _raise_for_response(response)


@router.post("/login/mfa")
async def login_mfa(body: LoginMfaRequest) -> dict:
    """Second step of a sign-in that answered 403 `mfa_required` - from /login
    or from /google/exchange. Proxied as-is: tokens (200), 401 for a wrong code
    or an expired `mfa_token`, 403 `auth_level_insufficient`, 429 while locked."""
    try:
        return await auth_client.login_mfa(
            mfa_token=body.mfa_token, method=body.method, code=body.code
        )
    except httpx.HTTPStatusError as exc:
        _raise_for_response(exc.response)


@router.post("/google/exchange")
async def google_exchange(body: GoogleExchangeRequest) -> dict:
    """Trades the single-use code of the Google redirect for tokens. The
    browser is sent to the auth service for the Google part (it needs no API
    key), but the auth service no longer puts tokens in the redirect URL - only
    a short-lived `code` - and the exchange goes through this backend so it
    carries our X-Api-Key (which makes the service apply the group's minimum
    sign-in level). Proxied as-is, including a 403 `mfa_required`: a user with
    a second factor finishes with /login/mfa, the Google code being spent."""
    try:
        return await auth_client.google_exchange(code=body.code)
    except httpx.HTTPStatusError as exc:
        _raise_for_response(exc.response)


@router.post("/portal-link")
async def portal_link(
    response: Response,
    body: PortalLinkRequest = PortalLinkRequest(),
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    _claims: dict = Depends(get_current_user_claims),
) -> dict:
    """The link from the profile page to the auth portal (My Account), with the
    user arriving already signed in. The frontend calls this when the user
    CLICKS (not when the page renders: the ticket lives about a minute and
    works once) and then sends the browser to the returned `url`.

    The token is verified locally first (`get_current_user_claims`), then
    forwarded with our X-Api-Key to the auth service, which checks the session
    is alive and was issued to this application (401 / 403 otherwise; an
    expired access token is the frontend's usual refresh-and-retry). Only the
    URL the auth service returned goes back - never a destination taken from
    the request - and only if it is an http(s) URL, so the portal link cannot
    be turned into anything else.

    The URL is a credential for a minute: it is neither logged nor stored here,
    and the answer is `no-store`."""
    try:
        ticket = await auth_client.portal_ticket(
            access_token=credentials.credentials, target=body.target
        )
    except httpx.HTTPStatusError as exc:
        _raise_for_response(exc.response)

    url = ticket.get("url") if isinstance(ticket, dict) else None
    parsed = urlparse(url) if isinstance(url, str) else None
    if parsed is None or parsed.scheme not in ("http", "https") or not parsed.netloc:
        # Not logged with the URL itself: it may hold a live ticket.
        raise HTTPException(status_code=502, detail="The account portal is not available")

    response.headers["Cache-Control"] = "no-store"
    return {"url": url}


@router.post("/refresh")
async def refresh(body: RefreshRequest) -> dict:
    """Exchanges a refresh token for a new access/refresh pair - this is what
    the frontend's apiFetch() calls transparently on a 401 before retrying
    the original request once."""
    try:
        return await auth_client.refresh(refresh_token=body.refresh_token)
    except httpx.HTTPStatusError as exc:
        _raise_for_response(exc.response)


@router.post("/logout", status_code=204)
async def logout(
    body: LogoutRequest,
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> None:
    """Revokes the refresh token upstream; the access token in the bearer
    header identifies which session to invalidate. No local state to clear -
    this app doesn't persist sessions of its own."""
    try:
        await auth_client.logout(access_token=credentials.credentials, refresh_token=body.refresh_token)
    except httpx.HTTPStatusError as exc:
        _raise_for_response(exc.response)


@router.post("/password-reset/request", status_code=204)
async def request_password_reset(body: PasswordResetRequestBody) -> None:
    """Asks the auth service to e-mail a reset link. The link leads to this
    app's own /reset-password page (FRONTEND_URL), which collects the new
    password and calls /password-reset/confirm. The service answers the same
    way whether or not the address is registered, so this does too."""
    reset_url = f"{get_settings().frontend_url.rstrip('/')}/reset-password"
    try:
        await auth_client.request_password_reset(email=body.email, reset_url=reset_url)
    except httpx.HTTPStatusError as exc:
        _raise_for_response(exc.response)


@router.post("/password-reset/confirm", status_code=204)
async def confirm_password_reset(body: PasswordResetConfirmBody) -> None:
    """Sets the new password for the token from the reset e-mail."""
    try:
        await auth_client.confirm_password_reset(token=body.token, new_password=body.new_password)
    except httpx.HTTPStatusError as exc:
        _raise_for_response(exc.response)


@router.post("/me/change-password", status_code=204)
async def change_password(
    body: ChangePasswordBody,
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> None:
    """Changes the signed-in user's password; the auth service checks the
    current one. Identity lives upstream, so nothing changes locally."""
    try:
        await auth_client.change_password(
            access_token=credentials.credentials,
            current_password=body.current_password,
            new_password=body.new_password,
        )
    except httpx.HTTPStatusError as exc:
        _raise_for_response(exc.response)


@router.get("/me")
async def me(
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
) -> dict:
    """Ensures a local user row exists (via get_current_user) and returns the
    live profile from the auth service - not cached locally, so it's always
    current and never duplicates identity data this app doesn't own.

    Per the published MeResponse schema, consent_required and
    application_group_id are always present; user is populated only once
    consent is granted. We convert consent_required into the same 403 shape
    /login already uses, so the frontend has one code path for both (this
    also covers entry points that skip /login's own check, e.g. Google
    OAuth). `.get("user") or result` is kept as a defensive fallback for an
    earlier observed state where a granted response had no wrapper at all -
    cheap insurance, shouldn't trigger against the current schema.

    application_group_id is merged into the flat response so callers (e.g.
    the Account page) can use it for the group-attributes endpoints below
    without a second round trip."""
    try:
        result = await auth_client.get_me(access_token=credentials.credentials)
    except httpx.HTTPStatusError as exc:
        _raise_for_response(exc.response)

    if result.get("consent_required"):
        raise HTTPException(
            status_code=403,
            detail={
                "consent_required": True,
                "application_group_id": result.get("application_group_id"),
            },
        )
    user = result.get("user") or result

    current_user = await _check_admin(credentials, current_user, result.get("application_group_id"), db)

    return {
        **user,
        "application_group_id": result.get("application_group_id"),
        # Locally-sourced, not part of the auth service's own identity data.
        "is_admin": current_user.is_admin,
    }


@router.patch("/me")
async def update_me(
    body: UserUpdate,
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:
    """Proxies core profile fields to the auth service. No application_group_id
    in the response - that value doesn't change on a profile edit, and the
    frontend already has it from the initial GET /me."""
    try:
        return await auth_client.update_me(
            access_token=credentials.credentials,
            payload=body.model_dump(exclude_none=True),
        )
    except httpx.HTTPStatusError as exc:
        _raise_for_response(exc.response)


@router.get("/me/group-attributes/{group_id}")
async def get_group_attributes(
    group_id: str,
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:
    """{application_group_id, user_data, updated_at} - user_data only,
    system_data is never included (hidden by the auth service itself)."""
    try:
        return await auth_client.get_group_attributes(
            access_token=credentials.credentials, group_id=group_id
        )
    except httpx.HTTPStatusError as exc:
        _raise_for_response(exc.response)


@router.patch("/me/group-attributes/{group_id}")
async def update_group_attributes(
    group_id: str,
    body: UserDataUpdate,
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> dict:
    """Replaces the ENTIRE user_data object upstream - callers must send the
    full desired object (merged with whatever they already fetched), not
    just the changed keys."""
    try:
        return await auth_client.update_group_attributes(
            access_token=credentials.credentials,
            group_id=group_id,
            user_data=body.user_data or {},
        )
    except httpx.HTTPStatusError as exc:
        _raise_for_response(exc.response)


@router.get("/group-info")
async def group_info() -> dict:
    """{id, name, description, scopes} for the group identified by our own
    X-Api-Key - needs no user token, used to render the consent page."""
    try:
        return await auth_client.get_group_info()
    except httpx.HTTPStatusError as exc:
        _raise_for_response(exc.response)


@router.post("/consent/{group_id}/grant", status_code=204)
async def grant_consent(
    group_id: str,
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> None:
    """Called from our own /consent page (not the auth service's hosted one)
    once the user agrees to the scopes shown via GET /group-info."""
    try:
        await auth_client.grant_consent(group_id=group_id, access_token=credentials.credentials)
    except httpx.HTTPStatusError as exc:
        _raise_for_response(exc.response)


@router.post("/consent/{group_id}/reject", status_code=204)
async def reject_consent(
    group_id: str,
    credentials: HTTPAuthorizationCredentials = Depends(bearer_scheme),
) -> None:
    """Called from our own /consent page when the user declines; the
    frontend follows this with a navigate to /consent-rejected."""
    try:
        await auth_client.reject_consent(group_id=group_id, access_token=credentials.credentials)
    except httpx.HTTPStatusError as exc:
        _raise_for_response(exc.response)
