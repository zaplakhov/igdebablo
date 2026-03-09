"""
Regression-тесты cookie-based login контракта.
"""

from __future__ import annotations

from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.config import settings
from app.database import get_db
from app.main import app
from app.models.user import User, UserGroup
from app.utils.auth import get_password_hash


def _build_client(tmp_path, *, base_url: str = "http://testserver"):
    database_path = tmp_path / "auth-cookie-contract.db"
    engine = create_engine(f"sqlite:///{database_path}", connect_args={"check_same_thread": False})
    session_local = sessionmaker(autocommit=False, autoflush=False, bind=engine)
    User.__table__.create(bind=engine, checkfirst=True)
    session = session_local()

    def override_get_db():
        try:
            yield session
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    client = TestClient(app, base_url=base_url)
    return client, session, engine


def _create_user(db_session, *, email: str, password: str) -> User:
    user = User(
        email=email,
        password_hash=get_password_hash(password),
        is_active=True,
        is_admin=False,
        user_group=UserGroup.FREE,
        is_superadmin=False,
        onboarding_completed=True,
    )
    db_session.add(user)
    db_session.commit()
    db_session.refresh(user)
    return user


def test_login_sets_dev_friendly_cookie_and_me_works_via_cookie_session(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "DEBUG", True)
    monkeypatch.setattr(settings, "AUTH_COOKIE_SECURE", None)

    client, session, engine = _build_client(tmp_path)
    try:
        user = _create_user(session, email="cookie-user@example.com", password="test-password-123")

        response = client.post(
            "/api/auth/login",
            data={"username": str(user.email), "password": "test-password-123"},
        )

        assert response.status_code == 200
        set_cookie = response.headers["set-cookie"]
        assert "access_token=" in set_cookie
        assert "HttpOnly" in set_cookie
        assert "SameSite=lax" in set_cookie
        assert "Secure" not in set_cookie
        assert client.cookies.get("access_token") is not None

        me_response = client.get("/api/auth/me")

        assert me_response.status_code == 200
        payload = me_response.json()
        assert payload["id"] == user.id
        assert payload["email"] == user.email
    finally:
        client.close()
        app.dependency_overrides.clear()
        session.close()
        User.__table__.drop(bind=engine, checkfirst=True)


def test_secure_cookie_stays_enabled_for_production_safe_branch(tmp_path, monkeypatch) -> None:
    monkeypatch.setattr(settings, "DEBUG", False)
    monkeypatch.setattr(settings, "AUTH_COOKIE_SECURE", None)

    client, session, engine = _build_client(tmp_path, base_url="https://testserver")
    try:
        user = _create_user(session, email="prod-cookie@example.com", password="test-password-123")

        response = client.post(
            "/api/auth/login",
            data={"username": str(user.email), "password": "test-password-123"},
        )

        assert response.status_code == 200
        assert settings.auth_cookie_secure_default is True
        assert "Secure" in response.headers["set-cookie"]
    finally:
        client.close()
        app.dependency_overrides.clear()
        session.close()
        User.__table__.drop(bind=engine, checkfirst=True)
