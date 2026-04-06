from datetime import datetime
from pydantic import BaseModel, EmailStr, Field, field_validator

from app.models.user import Role
from app.schemas.common import validate_password_complexity


# ---------------------------------------------------------------------------
# Shared
# ---------------------------------------------------------------------------

class UserBase(BaseModel):
    email: EmailStr
    full_name: str = Field(min_length=2, max_length=255)


# ---------------------------------------------------------------------------
# Request bodies
# ---------------------------------------------------------------------------

class UserCreate(UserBase):
    """Admin-only: create a user with an explicit role."""
    # bcrypt silently truncates at 72 bytes — cap here to make that explicit
    password: str = Field(min_length=8, max_length=72)
    role: Role = Role.VIEWER

    @field_validator("password")
    @classmethod
    def password_complexity(cls, v: str) -> str:
        return validate_password_complexity(v)


class UserUpdate(BaseModel):
    """Admin-only: update any subset of a user's mutable fields."""
    full_name: str | None = Field(default=None, min_length=2, max_length=255)
    role: Role | None = None
    is_active: bool | None = None


# ---------------------------------------------------------------------------
# Responses
# ---------------------------------------------------------------------------

class UserResponse(UserBase):
    id: str
    role: Role
    is_active: bool
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class UserSummary(BaseModel):
    """Lightweight user representation embedded in other responses."""
    id: str
    full_name: str
    email: EmailStr

    model_config = {"from_attributes": True}
