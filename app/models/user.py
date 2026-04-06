import enum
import uuid
from datetime import datetime, timezone

from sqlalchemy import Boolean, Column, DateTime, Enum as SAEnum, String
from sqlalchemy.orm import relationship

from app.db.session import Base


def _utcnow() -> datetime:
    """Timezone-aware UTC now — avoids the Python 3.12 utcnow() deprecation."""
    return datetime.now(timezone.utc)


class Role(str, enum.Enum):
    """Defines what a user is allowed to do in the system.

    VIEWER   — read-only access to records and the basic dashboard summary.
    ANALYST  — read access + full dashboard insights and trend data.
    ADMIN    — full CRUD on records, plus user management.
    """

    VIEWER = "viewer"
    ANALYST = "analyst"
    ADMIN = "admin"


class User(Base):
    __tablename__ = "users"

    id: str = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))
    email: str = Column(String(255), unique=True, nullable=False, index=True)
    full_name: str = Column(String(255), nullable=False)
    hashed_password: str = Column(String(255), nullable=False)
    role: Role = Column(SAEnum(Role), nullable=False, default=Role.VIEWER)
    is_active: bool = Column(Boolean, nullable=False, default=True)

    # Note: SQLite stores DateTime(timezone=True) as naive UTC strings —
    # timezone=True is a no-op at the DB layer for SQLite but ensures correct
    # behaviour when migrating to PostgreSQL (TIMESTAMPTZ).
    created_at: datetime = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: datetime = Column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    # Reverse relation — all records created by this user
    records = relationship("FinancialRecord", back_populates="created_by", foreign_keys="FinancialRecord.created_by_id")

    def __repr__(self) -> str:
        return f"<User id={self.id!r} email={self.email!r} role={self.role}>"
