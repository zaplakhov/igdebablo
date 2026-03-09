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


def test_users_list_is_available_for_moderator(tmp_path) -> None:
    database_path = tmp_path / "user-group-contract-list.db"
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
        moderator = _create_user(session, email="moderator@example.com", user_group=UserGroup.MODERATOR)
        _create_user(session, email="user@example.com", user_group=UserGroup.FREE)

        with TestClient(app) as client:
            response = client.get("/api/users/", headers=_auth_headers(moderator))

        assert response.status_code == 200
        payload = response.json()
        assert payload["total"] == 2
        assert payload["users"][0]["user_group"] in {"moderator", "free"}
    finally:
        app.dependency_overrides.clear()
        session.close()
        Subscription.__table__.drop(bind=engine, checkfirst=True)
        User.__table__.drop(bind=engine, checkfirst=True)


def test_change_group_requires_superadmin_and_returns_new_contract_fields(tmp_path) -> None:
    database_path = tmp_path / "user-group-contract-patch.db"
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
        superadmin = _create_user(
            session,
            email="superadmin@example.com",
            user_group=UserGroup.ADMIN,
            is_superadmin=True,
        )
        target = _create_user(session, email="target@example.com", user_group=UserGroup.FREE)

        with TestClient(app) as client:
            forbidden = client.patch(
                f"/api/users/{target.id}/group",
                headers=_auth_headers(admin),
                json={"user_group": "moderator"},
            )
            allowed = client.patch(
                f"/api/users/{target.id}/group",
                headers=_auth_headers(superadmin),
                json={"user_group": "moderator"},
            )

        assert forbidden.status_code == 403
        assert allowed.status_code == 200
        payload = allowed.json()
        assert payload["user_group"] == "moderator"
        assert payload["is_admin"] is True
        assert payload["can_manage_users"] is False
        assert payload["can_change_user_groups"] is False
        assert payload["is_superadmin"] is False
    finally:
        app.dependency_overrides.clear()
        session.close()
        Subscription.__table__.drop(bind=engine, checkfirst=True)
        User.__table__.drop(bind=engine, checkfirst=True)
