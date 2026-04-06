"""
Financial record routes.

GET    /records          — list records with filters + pagination (VIEWER+)
POST   /records          — create a record (ADMIN only)
GET    /records/{id}     — get a single record (VIEWER+)
PATCH  /records/{id}     — update a record (ADMIN only)
DELETE /records/{id}     — soft-delete a record (ADMIN only)
"""

from datetime import date

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import get_current_active_user, require_roles
from app.db.session import get_db
from app.models.record import RecordType
from app.models.user import Role, User
from app.schemas.common import PagedResponse
from app.schemas.record import RecordCreate, RecordFilters, RecordResponse, RecordUpdate
from app.services.record_service import RecordService

router = APIRouter(prefix="/records", tags=["Financial Records"])


@router.get(
    "",
    response_model=PagedResponse[RecordResponse],
    summary="List financial records",
    description=(
        "Returns a paginated, filterable list of financial records. "
        "**VIEWERs** see only their own records. "
        "**ANALYSTs and ADMINs** see all records."
    ),
)
def list_records(
    # Pagination
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    # Filters
    type: RecordType | None = Query(default=None),
    category: str | None = Query(default=None),
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    search: str | None = Query(default=None, description="Substring match on category or notes."),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    if date_from and date_to and date_to < date_from:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="`date_to` must not be earlier than `date_from`.",
        )
    filters = RecordFilters(
        type=type,
        category=category,
        date_from=date_from,
        date_to=date_to,
        search=search,
    )
    svc = RecordService(db)
    skip = (page - 1) * page_size
    # VIEWERs are scoped to their own records; ANALYSTs and ADMINs see all.
    viewer_id = current_user.id if current_user.role == Role.VIEWER else None
    records, total = svc.list_records(filters=filters, skip=skip, limit=page_size, viewer_user_id=viewer_id)
    return PagedResponse.build(
        items=[RecordResponse.model_validate(r) for r in records],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=RecordResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a financial record (admin only)",
)
def create_record(
    payload: RecordCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.ADMIN)),
):
    return RecordService(db).create(payload, creator=current_user)


@router.get(
    "/{record_id}",
    response_model=RecordResponse,
    summary="Get a single record",
)
def get_record(
    record_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_active_user),
):
    return RecordService(db).get_by_id(record_id)


@router.patch(
    "/{record_id}",
    response_model=RecordResponse,
    summary="Update a record (admin only)",
    dependencies=[Depends(require_roles(Role.ADMIN))],
)
def update_record(
    record_id: str,
    payload: RecordUpdate,
    db: Session = Depends(get_db),
):
    return RecordService(db).update(record_id, payload)


@router.delete(
    "/{record_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Soft-delete a record (admin only)",
    description=(
        "Marks the record as deleted. Excluded from all queries but retained "
        "in the database for audit purposes. This action is not reversible via the API."
    ),
    dependencies=[Depends(require_roles(Role.ADMIN))],
)
def delete_record(record_id: str, db: Session = Depends(get_db)):
    RecordService(db).delete(record_id)
