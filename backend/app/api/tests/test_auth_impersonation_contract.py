"""
Module: test_auth_impersonation_contract
Role: контрактные тесты impersonation cookies и logout restore semantics
Source of Truth: backend/app/api/tests/test_auth_impersonation_contract.py

Uses:
  app.database:get_db: true
  app.main:app: true
  app.models.subscription:Subscription: true
  app.models.user:User: true
  app.models.user:UserGroup: true
  app.services.auth_service:AuthService: true
  app.utils.auth:get_password_hash: true

Used by:
  pytest:backend/app/api/tests/test_auth_impersonation_contract.py: true

Glossary: ai/glossary/auth.md
"""
from pathlib import Path
import os
import sys

BACKEND_ROOT = Path(__file__).resolve().parents[4] / "backend"
if str(BACKEND_ROOT) not in sys.path:
    sys.path.insert(0, str(BACKEND_ROOT))

os.environ.setdefault("JWT_SECRET", "test-jwt-secret")

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import get_db
from app.main import app
from app.models.subscription import Subscription
from app.models.user import User, UserGroup
from app.services.auth_service import AuthService
from app.utils.auth import get_password_hash


def _create_user(
    db_session,
    *,
    email: str,
    user_group: UserGroup,
    is_superadmin: bool = False,
    is_active: bool = True,
) -> User:
    user = User(
        email=email,
        password_hash=get_password_hash("test-password-123"),
        is_active=is_active,
        is_admin=user_group in {UserGroup.ADMIN, UserGroup.MODERATOR},
        user_group=user_group,
        is_superadmin=is_superadmin,
        onboarding_completed=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def _auth_headers(user: User) -> dict[str, str]:
    token = AuthService.create_token_for_user(user)
    return {"Authorization": f"Bearer {token}"}


def _setup_test_db(tmp_path):
    database_path = tmp_path / "auth-impersonation-contract.db"
    engine = create_engine(f"sqlite:///{database_path}", connect_args={"check_same_thread": False})
    session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    User.__table__.create(bind=engine, checkfirst=True)
    Subscription.__table__.create(bind=engine, checkfirst=True)
    session = session_local()

    def override_get_db():
        try:
            yield session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    return engine, session


def _teardown_test_db(engine, session) -> None:
    app.dependency_overrides.clear()
    session.close()
    Subscription.__table__.drop(bind=engine, checkfirst=True)
    User.__table__.drop(bind=engine, checkfirst=True)


def test_impersonation_endpoint_sets_effective_and_return_cookies(tmp_path) -> None:
    engine, session = _setup_test_db(tmp_path)
    try:
        superadmin = _create_user(session, email="superadmin@example.com", user_group=UserGroup.ADMIN, is_superadmin=True)
        target = _create_user(session, email="target@example.com", user_group=UserGroup.FREE)

        with TestClient(app) as client:
            response = client.post(f"/api/users/{target.id}/impersonate", headers=_auth_headers(superadmin))

        assert response.status_code == 200
        payload = response.json()
        set_cookie_headers = response.headers.get_list("set-cookie")
        assert any("access_token=" in header for header in set_cookie_headers)
        assert any("admin_return_token=" in header for header in set_cookie_headers)
        assert payload["is_impersonating"] is True
        assert payload["impersonator_user_id"] == superadmin.id
        assert payload["impersonator_email"] == superadmin.email
        assert payload["can_return_to_impersonator"] is True
    finally:
        _teardown_test_db(engine, session)


def test_impersonation_rejects_self_and_nested_sessions(tmp_path) -> None:
    engine, session = _setup_test_db(tmp_path)
    try:
        superadmin = _create_user(session, email="superadmin@example.com", user_group=UserGroup.ADMIN, is_superadmin=True)
        second_superadmin = _create_user(session, email="backup@example.com", user_group=UserGroup.ADMIN, is_superadmin=True)
        target = _create_user(session, email="target@example.com", user_group=UserGroup.FREE)

        with TestClient(app) as client:
            self_response = client.post(f"/api/users/{superadmin.id}/impersonate", headers=_auth_headers(superadmin))
            nested_seed = client.post(f"/api/users/{second_superadmin.id}/impersonate", headers=_auth_headers(superadmin))
            nested_response = client.post(f"/api/users/{target.id}/impersonate")

        assert self_response.status_code == 400
        assert nested_seed.status_code == 200
        assert nested_response.status_code == 409
    finally:
        _teardown_test_db(engine, session)


def test_impersonation_rejects_inactive_target(tmp_path) -> None:
    engine, session = _setup_test_db(tmp_path)
    try:
        superadmin = _create_user(session, email="superadmin@example.com", user_group=UserGroup.ADMIN, is_superadmin=True)
        inactive_user = _create_user(
            session,
            email="inactive@example.com",
            user_group=UserGroup.FREE,
            is_active=False,
        )

        with TestClient(app) as client:
            response = client.post(f"/api/users/{inactive_user.id}/impersonate", headers=_auth_headers(superadmin))

        assert response.status_code == 400
    finally:
        _teardown_test_db(engine, session)


def test_logout_restores_superadmin_when_return_cookie_present(tmp_path) -> None:
    engine, session = _setup_test_db(tmp_path)
    try:
        superadmin = _create_user(session, email="superadmin@example.com", user_group=UserGroup.ADMIN, is_superadmin=True)
        target = _create_user(session, email="target@example.com", user_group=UserGroup.FREE)

        with TestClient(app) as client:
            start_response = client.post(f"/api/users/{target.id}/impersonate", headers=_auth_headers(superadmin))
            logout_response = client.post("/api/auth/logout")

        assert start_response.status_code == 200
        assert logout_response.status_code == 200
        payload = logout_response.json()
        set_cookie_headers = logout_response.headers.get_list("set-cookie")
        assert payload["mode"] == "restored_admin"
        assert payload["user"]["email"] == superadmin.email
        assert payload["user"]["is_impersonating"] is False
        assert any("admin_return_token=" in header and "Max-Age=0" in header for header in set_cookie_headers)
    finally:
        _teardown_test_db(engine, session)


def test_logout_clears_both_cookies_for_regular_session(tmp_path) -> None:
    engine, session = _setup_test_db(tmp_path)
    try:
        admin = _create_user(session, email="admin@example.com", user_group=UserGroup.ADMIN)

        with TestClient(app) as client:
            response = client.post("/api/auth/logout", headers=_auth_headers(admin))

        assert response.status_code == 200
        payload = response.json()
        set_cookie_headers = response.headers.get_list("set-cookie")
        assert payload == {
            "mode": "logged_out",
            "user": None,
            "message": "Выход выполнен успешно",
        }
        assert any("access_token=" in header and "Max-Age=0" in header for header in set_cookie_headers)
        assert any("admin_return_token=" in header and "Max-Age=0" in header for header in set_cookie_headers)
    finally:
        _teardown_test_db(engine, session)


def test_logout_clears_cookies_when_return_token_is_invalid(tmp_path) -> None:
    engine, session = _setup_test_db(tmp_path)
    try:
        superadmin = _create_user(session, email="superadmin@example.com", user_group=UserGroup.ADMIN, is_superadmin=True)
        target = _create_user(session, email="target@example.com", user_group=UserGroup.FREE)

        with TestClient(app) as client:
            start_response = client.post(f"/api/users/{target.id}/impersonate", headers=_auth_headers(superadmin))
            assert start_response.status_code == 200

            client.cookies.set("admin_return_token", "Bearer invalid-token")
            logout_response = client.post("/api/auth/logout")

        assert logout_response.status_code == 401
        assert logout_response.json()["detail"] == "Сессия возврата недействительна"
        set_cookie_headers = logout_response.headers.get_list("set-cookie")
        assert any("access_token=" in header and "Max-Age=0" in header for header in set_cookie_headers)
        assert any("admin_return_token=" in header and "Max-Age=0" in header for header in set_cookie_headers)
    finally:
        _teardown_test_db(engine, session)


def test_logout_clears_cookies_when_effective_access_token_is_invalid(tmp_path) -> None:
    engine, session = _setup_test_db(tmp_path)
    try:
        superadmin = _create_user(session, email="superadmin@example.com", user_group=UserGroup.ADMIN, is_superadmin=True)
        target = _create_user(session, email="target@example.com", user_group=UserGroup.FREE)

        with TestClient(app) as client:
            start_response = client.post(f"/api/users/{target.id}/impersonate", headers=_auth_headers(superadmin))
            assert start_response.status_code == 200

            client.cookies.set("access_token", "Bearer invalid-token")
            logout_response = client.post("/api/auth/logout")

        assert logout_response.status_code == 200
        payload = logout_response.json()
        set_cookie_headers = logout_response.headers.get_list("set-cookie")
        assert payload["mode"] == "logged_out"
        assert payload["user"] is None
        assert any("access_token=" in header and "Max-Age=0" in header for header in set_cookie_headers)
        assert any("admin_return_token=" in header and "Max-Age=0" in header for header in set_cookie_headers)
    finally:
        _teardown_test_db(engine, session)
