from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

from app.database import get_db
from app.main import app
from app.models.subscription import Subscription, SubscriptionPlan, SubscriptionStatus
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


def test_superadmin_can_switch_user_to_subscription_and_sync_paid_access(tmp_path) -> None:
    database_path = tmp_path / "admin-user-groups-sync.db"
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
            response = client.patch(
                f"/api/users/{target.id}/group",
                headers=_auth_headers(superadmin),
                json={"user_group": "subscription"},
            )

        assert response.status_code == 200
        session.refresh(target)
        subscription = session.query(Subscription).filter(Subscription.user_id == target.id).one()
        assert target.user_group == UserGroup.SUBSCRIPTION
        assert target.is_admin is False
        assert subscription.plan == SubscriptionPlan.BASIC
        assert subscription.status == SubscriptionStatus.ACTIVE
    finally:
        app.dependency_overrides.clear()
        session.close()
        Subscription.__table__.drop(bind=engine, checkfirst=True)
        User.__table__.drop(bind=engine, checkfirst=True)


def test_superadmin_cannot_change_own_group_or_group_of_other_superadmin(tmp_path) -> None:
    database_path = tmp_path / "admin-user-groups-guards.db"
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
        second_superadmin = _create_user(session, email="backup@example.com", user_group=UserGroup.ADMIN, is_superadmin=True)

        with TestClient(app) as client:
            own_response = client.patch(
                f"/api/users/{superadmin.id}/group",
                headers=_auth_headers(superadmin),
                json={"user_group": "free"},
            )
            protected_response = client.patch(
                f"/api/users/{second_superadmin.id}/group",
                headers=_auth_headers(superadmin),
                json={"user_group": "moderator"},
            )

        assert own_response.status_code == 400
        assert protected_response.status_code == 400
    finally:
        app.dependency_overrides.clear()
        session.close()
        Subscription.__table__.drop(bind=engine, checkfirst=True)
        User.__table__.drop(bind=engine, checkfirst=True)
