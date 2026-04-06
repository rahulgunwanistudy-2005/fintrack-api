"""
Dashboard routes — aggregated analytics.

All dashboard routes require at minimum an active authenticated user.
Deeper insights (trends, category breakdown) require ANALYST or ADMIN.

GET /dashboard/summary          — totals snapshot (VIEWER+)
GET /dashboard/by-category      — per-category totals (ANALYST+)
GET /dashboard/trends           — monthly or weekly time-series (ANALYST+)
GET /dashboard/recent           — latest N records (VIEWER+)
"""

from datetime import date
from typing import Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user, require_roles
from app.db.session import get_db
from app.models.user import Role, User
from app.schemas.dashboard import (
    CategoryBreakdownResponse,
    DashboardSummary,
    RecentActivityResponse,
    TrendsResponse,
)
from app.schemas.record import RecordFilters, RecordResponse
from app.services.dashboard_service import DashboardService
from app.services.record_service import RecordService

router = APIRouter(prefix="/dashboard", tags=["Dashboard"])

# Shared date-range query params
_DATE_FROM = Query(default=None, description="Inclusive start date (YYYY-MM-DD).")
_DATE_TO = Query(default=None, description="Inclusive end date (YYYY-MM-DD).")


@router.get(
    "/summary",
    response_model=DashboardSummary,
    summary="Overall financial snapshot",
    description="Returns total income, expenses, net balance, and record count. Available to all roles.",
)
def summary(
    date_from: date | None = _DATE_FROM,
    date_to: date | None = _DATE_TO,
    db: Session = Depends(get_db),
    _: User = Depends(get_current_active_user),
):
    return DashboardService(db).get_summary(date_from=date_from, date_to=date_to)


@router.get(
    "/by-category",
    response_model=CategoryBreakdownResponse,
    summary="Income and expense totals grouped by category (analyst+)",
    description="Breaks down income and expenses per category. Requires **analyst** or **admin** role.",
    dependencies=[Depends(require_roles(Role.ANALYST, Role.ADMIN))],
)
def by_category(
    date_from: date | None = _DATE_FROM,
    date_to: date | None = _DATE_TO,
    db: Session = Depends(get_db),
):
    categories = DashboardService(db).get_category_breakdown(date_from=date_from, date_to=date_to)
    return CategoryBreakdownResponse(categories=categories)


@router.get(
    "/trends",
    response_model=TrendsResponse,
    summary="Time-series income vs expense trends (analyst+)",
    description=(
        "Returns income and expense totals bucketed by **month** or **week**. "
        "Useful for rendering time-series charts on the dashboard. "
        "Requires **analyst** or **admin** role."
    ),
    dependencies=[Depends(require_roles(Role.ANALYST, Role.ADMIN))],
)
def trends(
    period: Literal["monthly", "weekly"] = Query(default="monthly"),
    date_from: date | None = _DATE_FROM,
    date_to: date | None = _DATE_TO,
    db: Session = Depends(get_db),
):
    data = DashboardService(db).get_trends(period=period, date_from=date_from, date_to=date_to)
    return TrendsResponse(period=period, data=data)


@router.get(
    "/recent",
    response_model=RecentActivityResponse,
    summary="Most recent financial records",
    description="Returns the latest records ordered by date descending. Useful for an activity feed.",
)
def recent_activity(
    limit: int = Query(default=10, ge=1, le=50, description="Number of records to return."),
    db: Session = Depends(get_db),
    _: User = Depends(get_current_active_user),
):
    records, total = RecordService(db).list_records(
        filters=RecordFilters(), skip=0, limit=limit, viewer_user_id=None
    )
    return RecentActivityResponse(
        records=[RecordResponse.model_validate(r) for r in records],
        total_records=total,
    )
