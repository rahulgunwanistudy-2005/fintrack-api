"""
RecordService handles all financial record operations.

Soft delete strategy: setting ``is_deleted = True`` rather than
physically removing rows preserves audit history and allows future
recovery without data loss.
"""

from datetime import date

from fastapi import HTTPException, status
from sqlalchemy import func, or_
from sqlalchemy.orm import Session, joinedload

from app.core.logging import get_logger
from app.models.record import FinancialRecord
from app.models.user import User
from app.schemas.record import RecordCreate, RecordFilters, RecordUpdate

logger = get_logger(__name__)


class RecordService:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Base query helpers
    # ------------------------------------------------------------------

    def _active_records(self):
        """Base query that always excludes soft-deleted rows."""
        return (
            self.db.query(FinancialRecord)
            .options(joinedload(FinancialRecord.created_by))
            .filter(FinancialRecord.is_deleted.is_(False))
        )

    # ------------------------------------------------------------------
    # Queries
    # ------------------------------------------------------------------

    def get_by_id(self, record_id: str) -> FinancialRecord:
        record = (
            self._active_records()
            .filter(FinancialRecord.id == record_id)
            .first()
        )
        if record is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Record not found.")
        return record

    def list_records(
        self,
        filters: RecordFilters,
        skip: int = 0,
        limit: int = 20,
        viewer_user_id: str | None = None,
    ) -> tuple[list[FinancialRecord], int]:
        """Return a paginated, filtered list of records.

        If ``viewer_user_id`` is provided, results are scoped to that user only
        (enforces the VIEWER role restriction). ANALYST and ADMIN pass None to
        see all records.
        """
        q = self._apply_filters(self._active_records(), filters)
        if viewer_user_id is not None:
            q = q.filter(FinancialRecord.created_by_id == viewer_user_id)
        total = q.count()
        records = q.order_by(FinancialRecord.date.desc(), FinancialRecord.created_at.desc()).offset(skip).limit(limit).all()
        return records, total

    # ------------------------------------------------------------------
    # Mutations
    # ------------------------------------------------------------------

    def create(self, payload: RecordCreate, creator: User) -> FinancialRecord:
        record = FinancialRecord(
            amount=payload.amount,
            type=payload.type,
            category=payload.category,
            date=payload.date,
            notes=payload.notes,
            created_by_id=creator.id,
        )
        self.db.add(record)
        self.db.commit()
        self.db.refresh(record)
        logger.debug("Record created: id=%s by user=%s", record.id, creator.id)
        # Reload with relationship
        return self.get_by_id(record.id)

    def update(self, record_id: str, payload: RecordUpdate) -> FinancialRecord:
        record = self.get_by_id(record_id)
        update_data = payload.model_dump(exclude_unset=True)
        for field, value in update_data.items():
            setattr(record, field, value)
        self.db.commit()
        self.db.refresh(record)
        logger.debug("Record updated: id=%s fields=%s", record_id, list(update_data.keys()))
        return self.get_by_id(record.id)

    def delete(self, record_id: str) -> None:
        """Soft-delete: marks the record as deleted without removing the row."""
        record = self.get_by_id(record_id)
        record.is_deleted = True
        self.db.commit()
        logger.debug("Record soft-deleted: id=%s", record_id)

    # ------------------------------------------------------------------
    # Internal helpers
    # ------------------------------------------------------------------

    def _apply_filters(self, query, filters: RecordFilters):
        if filters.type is not None:
            query = query.filter(FinancialRecord.type == filters.type)
        if filters.category is not None:
            query = query.filter(FinancialRecord.category == filters.category.lower())
        if filters.date_from is not None:
            query = query.filter(FinancialRecord.date >= filters.date_from)
        if filters.date_to is not None:
            query = query.filter(FinancialRecord.date <= filters.date_to)
        if filters.search is not None:
            # Escape LIKE metacharacters so user input is treated as a literal string.
            # Without this, a search for "%" matches every record and "_" matches any
            # single character — logic injection even though the query is parameterized.
            escaped = (
                filters.search.lower()
                .replace("\\", "\\\\")
                .replace("%", "\\%")
                .replace("_", "\\_")
            )
            term = f"%{escaped}%"
            query = query.filter(
                or_(
                    func.lower(FinancialRecord.category).like(term, escape="\\"),
                    func.lower(FinancialRecord.notes).like(term, escape="\\"),
                )
            )
        return query
