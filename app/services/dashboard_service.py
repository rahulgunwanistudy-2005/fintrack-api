"""
DashboardService computes all aggregated analytics.

All heavy lifting lives here — routes stay thin and are focused solely
on parameter binding and response shaping.

SQLite compatibility note: PostgreSQL's ``date_trunc`` is not available
in SQLite.  We use ``strftime`` instead, which is available in both
SQLite *and* most common SQL dialects via SQLAlchemy's ``func``.
"""

from datetime import date
from decimal import Decimal
from typing import Literal

from sqlalchemy import case, func
from sqlalchemy.orm import Session

from app.models.record import FinancialRecord, RecordType
from app.schemas.dashboard import (
    CategoryBreakdown,
    DashboardSummary,
    TrendDataPoint,
)


class DashboardService:
    def __init__(self, db: Session) -> None:
        self.db = db

    # ------------------------------------------------------------------
    # Active-record query base
    # ------------------------------------------------------------------

    def _base(self, date_from: date | None = None, date_to: date | None = None):
        q = self.db.query(FinancialRecord).filter(FinancialRecord.is_deleted.is_(False))
        if date_from:
            q = q.filter(FinancialRecord.date >= date_from)
        if date_to:
            q = q.filter(FinancialRecord.date <= date_to)
        return q

    # ------------------------------------------------------------------
    # Summary
    # ------------------------------------------------------------------

    def get_summary(
        self,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> DashboardSummary:
        income_expr = func.coalesce(
            func.sum(
                case((FinancialRecord.type == RecordType.INCOME, FinancialRecord.amount), else_=0)
            ),
            0,
        )
        expense_expr = func.coalesce(
            func.sum(
                case((FinancialRecord.type == RecordType.EXPENSE, FinancialRecord.amount), else_=0)
            ),
            0,
        )

        row = (
            self._base(date_from, date_to)
            .with_entities(
                income_expr.label("total_income"),
                expense_expr.label("total_expenses"),
                func.count(FinancialRecord.id).label("record_count"),
            )
            .one()
        )

        total_income = Decimal(str(row.total_income))
        total_expenses = Decimal(str(row.total_expenses))

        return DashboardSummary(
            total_income=total_income,
            total_expenses=total_expenses,
            net_balance=total_income - total_expenses,
            record_count=row.record_count,
            date_range_from=date_from,
            date_range_to=date_to,
        )

    # ------------------------------------------------------------------
    # Category breakdown
    # ------------------------------------------------------------------

    def get_category_breakdown(
        self,
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[CategoryBreakdown]:
        income_expr = func.coalesce(
            func.sum(
                case((FinancialRecord.type == RecordType.INCOME, FinancialRecord.amount), else_=0)
            ),
            0,
        )
        expense_expr = func.coalesce(
            func.sum(
                case((FinancialRecord.type == RecordType.EXPENSE, FinancialRecord.amount), else_=0)
            ),
            0,
        )

        rows = (
            self._base(date_from, date_to)
            .with_entities(
                FinancialRecord.category,
                income_expr.label("total_income"),
                expense_expr.label("total_expenses"),
                func.count(FinancialRecord.id).label("record_count"),
            )
            .group_by(FinancialRecord.category)
            .order_by(func.sum(FinancialRecord.amount).desc())
            .all()
        )

        return [
            CategoryBreakdown(
                category=row.category,
                total_income=Decimal(str(row.total_income)),
                total_expenses=Decimal(str(row.total_expenses)),
                net=Decimal(str(row.total_income)) - Decimal(str(row.total_expenses)),
                record_count=row.record_count,
            )
            for row in rows
        ]

    # ------------------------------------------------------------------
    # Trends
    # ------------------------------------------------------------------

    def get_trends(
        self,
        period: Literal["monthly", "weekly"] = "monthly",
        date_from: date | None = None,
        date_to: date | None = None,
    ) -> list[TrendDataPoint]:
        """Return income vs expense bucketed by week or month.

        SQLite's ``strftime`` is used for grouping:
        - monthly → ``strftime('%Y-%m', date)``  → "2024-03"
        - weekly  → ``strftime('%Y-W%W', date)`` → "2024-W12"
        """
        fmt = "%Y-%m" if period == "monthly" else "%Y-W%W"
        period_label = func.strftime(fmt, FinancialRecord.date).label("period_label")

        income_expr = func.coalesce(
            func.sum(
                case((FinancialRecord.type == RecordType.INCOME, FinancialRecord.amount), else_=0)
            ),
            0,
        )
        expense_expr = func.coalesce(
            func.sum(
                case((FinancialRecord.type == RecordType.EXPENSE, FinancialRecord.amount), else_=0)
            ),
            0,
        )

        rows = (
            self._base(date_from, date_to)
            .with_entities(
                period_label,
                income_expr.label("total_income"),
                expense_expr.label("total_expenses"),
            )
            .group_by(period_label)
            .order_by(period_label)
            .all()
        )

        return [
            TrendDataPoint(
                period_label=row.period_label,
                total_income=Decimal(str(row.total_income)),
                total_expenses=Decimal(str(row.total_expenses)),
                net=Decimal(str(row.total_income)) - Decimal(str(row.total_expenses)),
            )
            for row in rows
        ]
