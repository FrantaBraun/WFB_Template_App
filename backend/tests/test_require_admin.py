# Part of the With FBraun project template.
# Author: František Braun <frantisek.braun95@gmail.com>
# Freely available as a template for building custom applications.

"""Tests for app.api.deps.require_admin: the is_admin gate built on top of
get_current_user, and the role lookup it makes on the auth service so that
taking the ADMIN role away works without the user ever calling /api/auth/me."""

import uuid

import httpx
import pytest
import respx
from fastapi import Depends, FastAPI, HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from httpx import ASGITransport, AsyncClient, Response

import app.api.deps as deps
from app.config import get_settings
from app.database import get_db
from app.models.user import User

AUTH_URL = get_settings().auth_url
GROUP_INFO = f"{AUTH_URL}/api/auth/group-info"
ATTRIBUTES = f"{AUTH_URL}/api/auth/me/group-attributes/g1"


@pytest.fixture()
def stored_admin_flag_is_current():
    """Overrides conftest.py's fixture: these tests are about the real lookup."""


@pytest.fixture(autouse=True)
def _forget_group_id(monkeypatch):
    monkeypatch.setattr(deps, "_application_group_id", None)


async def _user(db_session, *, is_admin: bool) -> User:
    user = User(auth_sub=uuid.uuid4(), is_admin=is_admin)
    db_session.add(user)
    await db_session.commit()
    return user


async def _require_admin(user: User, db_session) -> User:
    return await deps.require_admin(
        credentials=HTTPAuthorizationCredentials(scheme="Bearer", credentials="the-token"),
        current_user=user,
        db=db_session,
    )


async def _status(user: User, db_session) -> int:
    with pytest.raises(HTTPException) as exc_info:
        await _require_admin(user, db_session)
    return exc_info.value.status_code


def _group_info():
    return respx.get(GROUP_INFO).mock(return_value=Response(200, json={"id": "g1"}))


def _role(role: str):
    return respx.get(ATTRIBUTES).mock(
        return_value=Response(200, json={"application_group_id": "g1", "role": role})
    )


@respx.mock
async def test_admin_role_passes(db_session):
    _group_info()
    attributes = _role("ADMIN")
    user = await _user(db_session, is_admin=True)

    assert await _require_admin(user, db_session) is user

    assert attributes.calls.last.request.headers["Authorization"] == "Bearer the-token"


@pytest.mark.parametrize("role", ["USER", "OPERATOR"])
@respx.mock
async def test_lost_admin_role_is_refused_and_clears_the_flag(db_session, role):
    _group_info()
    _role(role)
    user = await _user(db_session, is_admin=True)

    assert await _status(user, db_session) == 403

    await db_session.refresh(user)
    assert user.is_admin is False


@respx.mock
async def test_user_without_the_flag_is_refused_without_asking_the_auth_service(db_session):
    # No route is mocked: any request to the auth service would fail the test.
    user = await _user(db_session, is_admin=False)

    assert await _status(user, db_session) == 403


@respx.mock
async def test_group_id_is_asked_for_only_once(db_session):
    group_info = _group_info()
    attributes = _role("ADMIN")
    user = await _user(db_session, is_admin=True)

    await _require_admin(user, db_session)
    await _require_admin(user, db_session)

    assert group_info.call_count == 1
    assert attributes.call_count == 2


@pytest.mark.parametrize(
    ("upstream", "expected"), [(401, 401), (403, 403), (404, 503), (429, 503), (500, 503)]
)
@respx.mock
async def test_refused_role_lookup_never_lets_in(db_session, upstream, expected):
    _group_info()
    respx.get(ATTRIBUTES).mock(return_value=Response(upstream, json={"detail": "no"}))
    user = await _user(db_session, is_admin=True)

    assert await _status(user, db_session) == expected

    # Nothing is known about the role, so the flag is left alone.
    await db_session.refresh(user)
    assert user.is_admin is True


@pytest.mark.parametrize("url", [GROUP_INFO, ATTRIBUTES])
@respx.mock
async def test_unreachable_auth_service_answers_503(db_session, url):
    _group_info()
    _role("ADMIN")
    respx.get(url).mock(side_effect=httpx.ConnectError("down"))
    user = await _user(db_session, is_admin=True)

    assert await _status(user, db_session) == 503


@respx.mock
async def test_refused_api_key_answers_503_not_401(db_session):
    """A 401 would send the frontend into refreshing a session that is fine."""
    respx.get(GROUP_INFO).mock(return_value=Response(401, json={"detail": "bad key"}))
    user = await _user(db_session, is_admin=True)

    assert await _status(user, db_session) == 503


@respx.mock
async def test_demoted_admin_calling_an_admin_route_directly_is_refused(
    db_session, make_access_token, rsa_keypair, monkeypatch
):
    _, public_pem = rsa_keypair
    monkeypatch.setattr("app.security.jwt._public_key", public_pem)
    _group_info()
    attributes = _role("ADMIN")
    user = await _user(db_session, is_admin=True)
    headers = {"Authorization": f"Bearer {make_access_token(sub=str(user.auth_sub))}"}

    admin_app = FastAPI()
    admin_app.get("/admin", dependencies=[Depends(deps.require_admin)])(lambda: {})
    admin_app.dependency_overrides[get_db] = lambda: db_session

    async with AsyncClient(transport=ASGITransport(app=admin_app), base_url="http://test") as ac:
        assert (await ac.get("/admin", headers=headers)).status_code == 200

        attributes.mock(return_value=Response(200, json={"application_group_id": "g1", "role": "USER"}))

        assert (await ac.get("/admin", headers=headers)).status_code == 403
