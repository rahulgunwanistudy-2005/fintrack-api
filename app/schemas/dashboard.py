from datetime import date as DateType
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel

from app.schemas.record import RecordResponse


class DashboardSummary(BaseModel):
    """Top-level financial snapshot."""
    total_income: Decimal
    total_expenses: Decimal
    net_balance: Decimal
    record_count: int
    date_range_from: DateType | None
    date_range_to: DateType | None


class CategoryBreakdown(BaseModel):
    """Aggregate totals for a single category."""
    category: str
    total_income: Decimal
    total_expenses: Decimal
    net: Decimal
    record_count: int


class CategoryBreakdownResponse(BaseModel):
    categories: list[CategoryBreakdown]


class TrendDataPoint(BaseModel):
    """Income vs expense for a single time bucket (week or month)."""
    period_label: str          # e.g. "2024-03" or "2024-W12"
    total_income: Decimal
    total_expenses: Decimal
    net: Decimal


class TrendsResponse(BaseModel):
    period: Literal["monthly", "weekly"]
    data: list[TrendDataPoint]


class RecentActivityResponse(BaseModel):
    records: list[RecordResponse]
    total_records: int
