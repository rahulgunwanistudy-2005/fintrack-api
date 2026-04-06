import enum
import uuid
from datetime import date, datetime, timezone

from sqlalchemy import (
    Boolean,
    Column,
    Date,
    DateTime,
    Enum as SAEnum,
    ForeignKey,
    Numeric,
    String,
    Text,
    Index,
)
from sqlalchemy.orm import relationship

from app.db.session import Base


def _utcnow() -> datetime:
    """Timezone-aware UTC now — avoids the Python 3.12 utcnow() deprecation."""
    return datetime.now(timezone.utc)


class RecordType(str, enum.Enum):
    INCOME = "income"
    EXPENSE = "expense"


class FinancialRecord(Base):
    __tablename__ = "financial_records"

    id: str = Column(String(36), primary_key=True, default=lambda: str(uuid.uuid4()))

    # Core financial fields
    amount: float = Column(Numeric(15, 2), nullable=False)
    type: RecordType = Column(SAEnum(RecordType), nullable=False)
    category: str = Column(String(100), nullable=False)
    date: date = Column(Date, nullable=False)
    notes: str | None = Column(Text, nullable=True)

    # Soft-delete flag — records are never physically removed
    is_deleted: bool = Column(Boolean, nullable=False, default=False)

    # Audit fields
    # index=True because the viewer-scoping filter (WHERE created_by_id = ?) is the
    # most common query pattern for VIEWER-role users and needs to stay O(log n).
    created_by_id: str = Column(String(36), ForeignKey("users.id"), nullable=False, index=True)
    # Note: SQLite stores DateTime(timezone=True) as naive UTC strings —
    # timezone=True is a no-op at the DB layer for SQLite but ensures correct
    # behaviour when migrating to PostgreSQL (TIMESTAMPTZ).
    created_at: datetime = Column(DateTime(timezone=True), nullable=False, default=_utcnow)
    updated_at: datetime = Column(
        DateTime(timezone=True), nullable=False, default=_utcnow, onupdate=_utcnow
    )

    created_by = relationship("User", back_populates="records", foreign_keys=[created_by_id])

    # Composite index for the most common dashboard query pattern
    __table_args__ = (
        Index("ix_records_date_type", "date", "type"),
        Index("ix_records_category_deleted", "category", "is_deleted"),
    )

    def __repr__(self) -> str:
        return f"<FinancialRecord id={self.id!r} type={self.type} amount={self.amount}>"
