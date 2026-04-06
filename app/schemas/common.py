import math
from typing import Generic, TypeVar

from pydantic import BaseModel, Field

T = TypeVar("T")


# ---------------------------------------------------------------------------
# Shared validators — import and use in any schema that needs them
# ---------------------------------------------------------------------------

def validate_password_complexity(v: str) -> str:
    """Enforce a minimal password policy: at least 1 uppercase letter and 1 digit.

    Defined once here to avoid duplicating the same logic across RegisterRequest
    and UserCreate. If policy changes, update in exactly one place.
    """
    if not any(c.isupper() for c in v):
        raise ValueError("Password must contain at least one uppercase letter.")
    if not any(c.isdigit() for c in v):
        raise ValueError("Password must contain at least one digit.")
    return v


# ---------------------------------------------------------------------------
# Pagination
# ---------------------------------------------------------------------------

class PagedResponse(BaseModel, Generic[T]):
    items: list[T]
    total: int
    page: int
    page_size: int
    total_pages: int

    @classmethod
    def build(cls, items: list[T], total: int, page: int, page_size: int) -> "PagedResponse[T]":
        return cls(
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=math.ceil(total / page_size) if page_size else 1,
        )
