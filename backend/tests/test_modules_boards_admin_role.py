# Part of the With FBraun project template.
# Author: František Braun <frantisek.braun95@gmail.com>
# Freely available as a template for building custom applications.

"""Creating a category is for administrators (deps.get_active_admin), and like
require_admin it reads the role from the auth service again: the stored
is_admin flag alone must not let a demoted administrator in."""

import uuid

import httpx
import pytest
import respx
from fastapi import FastAPI
from httpx import ASGITransport, AsyncClient, Response
from sqlalchemy import delete, func, select

import app.api.deps as core_deps
from app.config import get_settings
from app.database import get_db
from app.models.user import User
from app.modules.boards.config import BoardsConfig, get_config
from app.modules.boards.models import Category, Post, Resonance
from app.modules.boards.router import router as boards_router

BASE = "/api/modules/boards"
AUTH_URL = get_settings().auth_url
GROUP_INFO = f"{AUTH_URL}/api/auth/group-info"
ATTRIBUTES = f"{AUTH_URL}/api/auth/me/group-attributes/g1"
ADMIN_ROUTES = ["/categories", "/categories/check"]
DRAFT = {"title": "Gardening", "description": "Plants, soil and the seasons"}

_app = FastAPI()
_app.include_router(boards_router, prefix=BASE)


@pytest.fixture()
def stored_admin_flag_is_current():
    """Overrides conftest.py's fixture: these tests are about the real lookup."""


@pytest.fixture(autouse=True)
async def _overrides(db_session, rsa_keypair, monkeypatch):
    await db_session.execute(delete(Resonance))
    await db_session.execute(delete(Post))
    await db_session.execute(delete(Category))
    _, public_pem = rsa_keypair
    monkeypatch.setattr("app.security.jwt._public_key", public_pem)
    monkeypatch.setattr(core_deps, "_application_group_id", None)
    _app.dependency_overrides[get_db] = lambda: db_session
    _app.dependency_overrides[get_config] = lambda: BoardsConfig(page_size=20)
    yield
    _app.dependency_overrides.clear()


@pytest.fixture()
async def client():
    async with AsyncClient(transport=ASGITransport(app=_app), base_url="http://test") as ac:
        yield ac


@pytest.fixture()
def make_admin(db_session, make_access_token):
    """A user whose stored flag says administrator, with their request headers."""

    async def _make(**fields) -> tuple[User, dict]:
        sub = uuid.uuid4()
        user = User(auth_sub=sub, is_admin=True, **fields)
        db_session.add(user)
        await db_session.commit()
        return user, {"Authorization": f"Bearer {make_access_token(sub=str(sub))}"}

    return _make


def _role(role: str):
    respx.get(GROUP_INFO).mock(return_value=Response(200, json={"id": "g1"}))
    return respx.get(ATTRIBUTES).mock(
        return_value=Response(200, json={"application_group_id": "g1", "role": role})
    )


async def _categories(db_session) -> int:
    return await db_session.scalar(select(func.count()).select_from(Category))


@pytest.mark.parametrize("path", ADMIN_ROUTES)
@respx.mock
async def test_demoted_admin_is_refused_and_loses_the_flag(client, db_session, make_admin, path):
    _role("USER")
    user, headers = await make_admin()

    resp = await client.post(f"{BASE}{path}", json=DRAFT, headers=headers)

    assert (resp.status_code, resp.json()["detail"]) == (403, {"code": "admin_required"})
    assert await _categories(db_session) == 0
    await db_session.refresh(user)
    assert user.is_admin is False


@pytest.mark.parametrize(("path", "status"), zip(ADMIN_ROUTES, [201, 200]))
@respx.mock
async def test_admin_role_passes(client, make_admin, path, status):
    attributes = _role("ADMIN")
    _, headers = await make_admin()

    resp = await client.post(f"{BASE}{path}", json=DRAFT, headers=headers)

    assert resp.status_code == status
    assert attributes.call_count == 1


@respx.mock
async def test_unreachable_auth_service_never_lets_in(client, db_session, make_admin):
    _role("ADMIN")
    respx.get(ATTRIBUTES).mock(side_effect=httpx.ConnectError("down"))
    _, headers = await make_admin()

    resp = await client.post(f"{BASE}/categories", json=DRAFT, headers=headers)

    assert resp.status_code == 503
    assert await _categories(db_session) == 0


@respx.mock
async def test_blocked_admin_is_told_so_without_asking_the_auth_service(client, make_admin):
    # No route is mocked: any request to the auth service would fail the test.
    _, headers = await make_admin(is_blocked=True)

    resp = await client.post(f"{BASE}/categories", json=DRAFT, headers=headers)

    assert resp.status_code == 403
    assert resp.json()["detail"]["code"] == "account_blocked"
