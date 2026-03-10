"""
Module: test_admin_impersonation
Role: интеграционные тесты start -> me -> logout -> me для admin impersonation
Source of Truth: backend/tests/integration/test_admin_impersonation.py

Uses:
  app.database:get_db: true
  app.main:app: true
  app.models.subscription:Subscription: true
  app.models.user:User: true
  app.models.user:UserGroup: true
  app.services.auth_service:AuthService: true
  app.utils.auth:get_password_hash: true

Used by:
  pytest:backend/tests/integration/test_admin_impersonation.py: true

Glossary: ai/glossary/auth.md
"""
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import get_db
from app.main import app
from app.models.subscription import Subscription
from app.models.user import User, UserGroup
from app.services.auth_service import AuthService
from app.utils.auth import get_password_hash


def _create_user(db_session, *, email: str, user_group: UserGroup, is_superadmin: bool = False) -> User:
    user = User(
        email=email,
        password_hash=get_password_hash("test-password-123"),
        is_active=True,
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


def test_superadmin_can_impersonate_user_and_return_via_logout(tmp_path) -> None:
    database_path = tmp_path / "admin-impersonation-happy-path.db"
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
    try:
        superadmin = _create_user(session, email="superadmin@example.com", user_group=UserGroup.ADMIN, is_superadmin=True)
        target = _create_user(session, email="target@example.com", user_group=UserGroup.FREE)

        with TestClient(app) as client:
            start_response = client.post(f"/api/users/{target.id}/impersonate", headers=_auth_headers(superadmin))
            impersonated_me = client.get("/api/auth/me")
            logout_response = client.post("/api/auth/logout")
            restored_me = client.get("/api/auth/me")

        assert start_response.status_code == 200
        assert impersonated_me.status_code == 200
        assert logout_response.status_code == 200
        assert restored_me.status_code == 200

        impersonated_payload = impersonated_me.json()
        logout_payload = logout_response.json()
        restored_payload = restored_me.json()

        assert impersonated_payload["id"] == target.id
        assert impersonated_payload["is_impersonating"] is True
        assert impersonated_payload["impersonator_email"] == superadmin.email
        assert impersonated_payload["can_return_to_impersonator"] is True

        assert logout_payload["mode"] == "restored_admin"
        assert logout_payload["user"]["id"] == superadmin.id
        assert logout_payload["user"]["is_impersonating"] is False

        assert restored_payload["id"] == superadmin.id
        assert restored_payload["is_impersonating"] is False
        assert restored_payload["impersonator_email"] is None
        assert restored_payload["can_return_to_impersonator"] is False
    finally:
        app.dependency_overrides.clear()
        session.close()
        Subscription.__table__.drop(bind=engine, checkfirst=True)
        User.__table__.drop(bind=engine, checkfirst=True)


def test_non_superadmin_cannot_start_impersonation(tmp_path) -> None:
    database_path = tmp_path / "admin-impersonation-forbidden.db"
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
    try:
        admin = _create_user(session, email="admin@example.com", user_group=UserGroup.ADMIN)
        target = _create_user(session, email="target@example.com", user_group=UserGroup.FREE)

        with TestClient(app) as client:
            response = client.post(f"/api/users/{target.id}/impersonate", headers=_auth_headers(admin))

        assert response.status_code == 403
    finally:
        app.dependency_overrides.clear()
        session.close()
        Subscription.__table__.drop(bind=engine, checkfirst=True)
        User.__table__.drop(bind=engine, checkfirst=True)


def test_impersonated_blocked_user_can_restore_superadmin_via_logout(tmp_path) -> None:
    database_path = tmp_path / "admin-impersonation-blocked-restore.db"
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
    try:
        superadmin = _create_user(session, email="superadmin@example.com", user_group=UserGroup.ADMIN, is_superadmin=True)
        target = _create_user(session, email="target@example.com", user_group=UserGroup.FREE)

        with TestClient(app) as client:
            start_response = client.post(f"/api/users/{target.id}/impersonate", headers=_auth_headers(superadmin))
            setattr(target, "is_active", False)
            session.add(target)
            session.commit()
            logout_response = client.post("/api/auth/logout")
            restored_me = client.get("/api/auth/me")

        assert start_response.status_code == 200
        assert logout_response.status_code == 200
        assert logout_response.json()["mode"] == "restored_admin"
        assert restored_me.status_code == 200
        assert restored_me.json()["id"] == superadmin.id
    finally:
        app.dependency_overrides.clear()
        session.close()
        Subscription.__table__.drop(bind=engine, checkfirst=True)
        User.__table__.drop(bind=engine, checkfirst=True)
