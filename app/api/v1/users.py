"""
User management routes — all require ADMIN role.

GET    /users          — list all users (paginated)
POST   /users          — create a user with an explicit role
GET    /users/{id}     — get a specific user
PATCH  /users/{id}     — update role, name, or active status
DELETE /users/{id}     — deactivate a user (never hard-delete)
"""

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session

from app.core.dependencies import require_roles
from app.db.session import get_db
from app.models.user import Role, User
from app.schemas.common import PagedResponse
from app.schemas.user import UserCreate, UserResponse, UserUpdate
from app.services.user_service import UserService

router = APIRouter(prefix="/users", tags=["Users"])


@router.get(
    "",
    response_model=PagedResponse[UserResponse],
    summary="List all users",
    dependencies=[Depends(require_roles(Role.ADMIN))],
)
def list_users(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    db: Session = Depends(get_db),
):
    svc = UserService(db)
    skip = (page - 1) * page_size
    users, total = svc.list_users(skip=skip, limit=page_size)
    return PagedResponse.build(
        items=[UserResponse.model_validate(u) for u in users],
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "",
    response_model=UserResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a user (admin only)",
    dependencies=[Depends(require_roles(Role.ADMIN))],
)
def create_user(payload: UserCreate, db: Session = Depends(get_db)):
    svc = UserService(db)
    return svc.create_user(payload)


@router.get(
    "/{user_id}",
    response_model=UserResponse,
    summary="Get a user by ID",
    dependencies=[Depends(require_roles(Role.ADMIN))],
)
def get_user(user_id: str, db: Session = Depends(get_db)):
    return UserService(db).get_by_id(user_id)


@router.patch(
    "/{user_id}",
    response_model=UserResponse,
    summary="Update a user's role, name, or active status",
    dependencies=[Depends(require_roles(Role.ADMIN))],
)
def update_user(user_id: str, payload: UserUpdate, db: Session = Depends(get_db)):
    return UserService(db).update_user(user_id, payload)


@router.delete(
    "/{user_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Deactivate a user",
    description=(
        "Sets `is_active = false`. The user record is **never** physically deleted "
        "to preserve audit history. A deactivated user cannot log in or make API calls."
    ),
)
def deactivate_user(
    user_id: str,
    db: Session = Depends(get_db),
    current_user: User = Depends(require_roles(Role.ADMIN)),
):
    if user_id == current_user.id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="You cannot deactivate your own account.",
        )
    UserService(db).update_user(user_id, UserUpdate(is_active=False))
