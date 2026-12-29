# Part of the With FBraun project template.
# Author: František Braun <frantisek.braun95@gmail.com>
# Freely available as a template for building custom applications.

"""Tests for app.security.jwt: public-key fetch/caching and local RS256
verification of access tokens (valid, expired, wrong-key, malformed, issued to
another application)."""

import time
import uuid

import pytest
import respx
from fastapi import HTTPException
from fastapi.security import HTTPAuthorizationCredentials
from httpx import ASGITransport, AsyncClient, Response

import app.security.jwt as jwt_module
from app.config import Settings, get_settings
from app.main import app, lifespan
from app.security.jwt import get_current_user_claims, get_public_key, require_app_ids
from app.services.auth_client import AuthClient
from tests.conftest import TEST_APP_ID, generate_rsa_keypair


def _credentials(token: str) -> HTTPAuthorizationCredentials:
    return HTTPAuthorizationCredentials(scheme="Bearer", credentials=token)


@respx.mock
async def test_get_public_key_fetches_and_caches(rsa_keypair, auth_test_settings):
    _, public_pem = rsa_keypair
    route = respx.get("https://auth.test/api/auth/public-key").mock(
        return_value=Response(200, json={"public_key": public_pem, "algorithm": "RS256"})
    )
    client = AuthClient(auth_test_settings)

    key1 = await get_public_key(client=client)
    key2 = await get_public_key(client=client)

    assert key1 == public_pem == key2
    assert route.call_count == 1
    await client.aclose()


async def test_valid_token_returns_claims(make_access_token, rsa_keypair, monkeypatch):
    _, public_pem = rsa_keypair
    monkeypatch.setattr(jwt_module, "_public_key", public_pem)
    token = make_access_token(sub="11111111-1111-1111-1111-111111111111", role_name="integrator")

    claims = await get_current_user_claims(_credentials(token))

    assert claims["sub"] == "11111111-1111-1111-1111-111111111111"
    assert claims["role_name"] == "integrator"


async def test_expired_token_raises_401(make_access_token, rsa_keypair, monkeypatch):
    _, public_pem = rsa_keypair
    monkeypatch.setattr(jwt_module, "_public_key", public_pem)
    token = make_access_token(exp=int(time.time()) - 10)

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user_claims(_credentials(token))

    assert exc_info.value.status_code == 401


async def test_token_signed_with_wrong_key_raises_401(make_access_token, rsa_keypair, monkeypatch):
    _, public_pem = rsa_keypair
    monkeypatch.setattr(jwt_module, "_public_key", public_pem)
    other_private_pem, _ = generate_rsa_keypair()

    import jwt as pyjwt

    forged = pyjwt.encode(
        {"sub": "attacker", "exp": int(time.time()) + 900}, other_private_pem, algorithm="RS256"
    )

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user_claims(_credentials(forged))

    assert exc_info.value.status_code == 401


async def test_malformed_token_raises_401(rsa_keypair, monkeypatch):
    _, public_pem = rsa_keypair
    monkeypatch.setattr(jwt_module, "_public_key", public_pem)

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user_claims(_credentials("not-a-jwt"))

    assert exc_info.value.status_code == 401


@pytest.mark.parametrize(
    "azp",
    [str(uuid.uuid4()), None, "", [TEST_APP_ID]],
    ids=["another application", "no azp", "empty azp", "not a string"],
)
async def test_token_of_another_application_raises_401(
    azp, make_access_token, rsa_keypair, monkeypatch
):
    _, public_pem = rsa_keypair
    monkeypatch.setattr(jwt_module, "_public_key", public_pem)

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user_claims(_credentials(make_access_token(azp=azp)))

    assert exc_info.value.status_code == 401
    assert exc_info.value.detail == "Token issued to another application"


async def test_every_listed_application_is_accepted(make_access_token, rsa_keypair, monkeypatch):
    _, public_pem = rsa_keypair
    monkeypatch.setattr(jwt_module, "_public_key", public_pem)
    sibling = uuid.uuid4()
    monkeypatch.setattr(get_settings(), "auth_app_ids", [uuid.UUID(TEST_APP_ID), sibling])

    for azp in (TEST_APP_ID, str(sibling)):
        claims = await get_current_user_claims(_credentials(make_access_token(azp=azp)))
        assert claims["azp"] == azp


async def test_no_configured_application_accepts_nothing(
    make_access_token, rsa_keypair, monkeypatch
):
    _, public_pem = rsa_keypair
    monkeypatch.setattr(jwt_module, "_public_key", public_pem)
    monkeypatch.setattr(get_settings(), "auth_app_ids", [])

    with pytest.raises(HTTPException) as exc_info:
        await get_current_user_claims(_credentials(make_access_token()))

    assert exc_info.value.status_code == 401


async def test_protected_route_answers_401_to_another_applications_token(
    make_access_token, rsa_keypair, monkeypatch
):
    _, public_pem = rsa_keypair
    monkeypatch.setattr(jwt_module, "_public_key", public_pem)
    token = make_access_token(azp=str(uuid.uuid4()))

    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as http:
        response = await http.get(
            "/api/account/me", headers={"Authorization": f"Bearer {token}"}
        )

    assert response.status_code == 401


async def test_startup_stops_without_app_ids(monkeypatch):
    monkeypatch.setattr(get_settings(), "auth_app_ids", [])

    with pytest.raises(RuntimeError, match="AUTH_APP_IDS"):
        async with lifespan(app):
            pass


def test_app_ids_are_read_from_the_environment(monkeypatch):
    first, second = uuid.uuid4(), uuid.uuid4()
    # Upper case on purpose: the ids are parsed, so they still match `azp`.
    monkeypatch.setenv("AUTH_APP_IDS", f'["{str(first).upper()}", "{second}"]')

    assert Settings().auth_app_ids == [first, second]
    require_app_ids()  # the running settings hold TEST_APP_ID, so no error
