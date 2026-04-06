"""
Test configuration and shared fixtures.

All tests use an **in-memory SQLite** database that is created fresh for
every test function, guaranteeing full isolation between tests.
"""

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app.db.session import Base, get_db
from app.main import app
from app.core.security import create_access_token, hash_password
from app.models.user import Role, User
from app.models.record import FinancialRecord, RecordType
from datetime import date


# ---------------------------------------------------------------------------
# In-memory database engine (shared across the single connection for SQLite)
# ---------------------------------------------------------------------------

TEST_DATABASE_URL = "sqlite://"  # pure in-memory

engine = create_engine(
    TEST_DATABASE_URL,
    connect_args={"check_same_thread": False},
    poolclass=StaticPool,
)

@event.listens_for(engine, "connect")
def enable_fk(dbapi_conn, _):
    cursor = dbapi_conn.cursor()
    cursor.execute("PRAGMA foreign_keys=ON")
    cursor.close()

TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=engine)


@pytest.fixture(autouse=True)
def reset_db():
    """Drop and recreate all tables before each test."""
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)
    yield
    Base.metadata.drop_all(bind=engine)


@pytest.fixture
def db():
    session = TestingSessionLocal()
    try:
        yield session
    finally:
        session.close()


@pytest.fixture
def client(db):
    """TestClient wired to the in-memory DB via dependency override."""
    def override_get_db():
        try:
            yield db
        finally:
            pass

    app.dependency_overrides[get_db] = override_get_db
    with TestClient(app, raise_server_exceptions=True) as c:
        yield c
    app.dependency_overrides.clear()


# ---------------------------------------------------------------------------
# User factory helpers
# ---------------------------------------------------------------------------

def make_user(db, email: str, role: Role, password: str = "Password1") -> User:
    user = User(
        email=email,
        full_name=f"Test {role.value.title()}",
        hashed_password=hash_password(password),
        role=role,
        is_active=True,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def auth_headers(user: User) -> dict:
    token = create_access_token(subject=user.id)
    return {"Authorization": f"Bearer {token}"}


# ---------------------------------------------------------------------------
# Reusable user fixtures
# ---------------------------------------------------------------------------

@pytest.fixture
def admin_user(db):
    return make_user(db, "admin@test.com", Role.ADMIN)

@pytest.fixture
def analyst_user(db):
    return make_user(db, "analyst@test.com", Role.ANALYST)

@pytest.fixture
def viewer_user(db):
    return make_user(db, "viewer@test.com", Role.VIEWER)

@pytest.fixture
def admin_headers(admin_user):
    return auth_headers(admin_user)

@pytest.fixture
def analyst_headers(analyst_user):
    return auth_headers(analyst_user)

@pytest.fixture
def viewer_headers(viewer_user):
    return auth_headers(viewer_user)


# ---------------------------------------------------------------------------
# Record factory
# ---------------------------------------------------------------------------

def make_record(
    db,
    creator: User,
    amount: float = 100.00,
    record_type: RecordType = RecordType.INCOME,
    category: str = "salary",
    record_date: date | None = None,
    notes: str | None = None,
) -> FinancialRecord:
    record = FinancialRecord(
        amount=amount,
        type=record_type,
        category=category,
        date=record_date or date.today(),
        notes=notes,
        created_by_id=creator.id,
    )
    db.add(record)
    db.commit()
    db.refresh(record)
    return record
