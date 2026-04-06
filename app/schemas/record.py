from datetime import date as DateType
from datetime import datetime
from decimal import Decimal

from pydantic import BaseModel, Field, field_validator

from app.models.record import RecordType
from app.schemas.user import UserSummary


# ---------------------------------------------------------------------------
# Shared base — validators defined once, inherited by Create and Update
# check_fields=False tells Pydantic the fields are defined on subclasses,
# not on this base — this is the correct pattern for shared validator inheritance.
# ---------------------------------------------------------------------------

class RecordBase(BaseModel):
    """Common validators shared by RecordCreate and RecordUpdate.

    Defined once here so that if business rules change (e.g. max decimal places,
    category normalisation) there is exactly one place to update.
    """

    @field_validator("amount", mode="before", check_fields=False)
    @classmethod
    def max_two_decimal_places(cls, v: Decimal | None) -> Decimal | None:
        if v is not None and Decimal(str(v)).as_tuple().exponent < -2:
            raise ValueError("Amount must have at most 2 decimal places.")
        return v

    @field_validator("category", mode="before", check_fields=False)
    @classmethod
    def normalise_category(cls, v: str | None) -> str | None:
        """Store categories in lowercase to prevent 'Food' vs 'food' duplicates."""
        return v.strip().lower() if v is not None else None


# ---------------------------------------------------------------------------
# Request bodies
# ---------------------------------------------------------------------------

class RecordCreate(RecordBase):
    amount: Decimal = Field(gt=0, description="Must be a positive value. Max 2 decimal places.")
    type: RecordType
    category: str = Field(min_length=1, max_length=100)
    date: DateType
    notes: str | None = Field(default=None, max_length=1000)


class RecordUpdate(RecordBase):
    """All fields are optional — PATCH semantics."""
    amount: Decimal | None = Field(default=None, gt=0)
    type: RecordType | None = None
    category: str | None = Field(default=None, min_length=1, max_length=100)
    date: DateType | None = None
    notes: str | None = Field(default=None, max_length=1000)


# ---------------------------------------------------------------------------
# Filters (passed as query parameters)
# ---------------------------------------------------------------------------

class RecordFilters(BaseModel):
    """Query-parameter filter bag for the record listing endpoint."""
    type: RecordType | None = None
    category: str | None = None
    date_from: DateType | None = None
    date_to: DateType | None = None
    search: str | None = Field(
        default=None,
        description="Substring match against category and notes.",
    )

    @field_validator("date_to")
    @classmethod
    def date_to_must_not_precede_date_from(cls, v: DateType | None, info) -> DateType | None:
        date_from = info.data.get("date_from")
        if v is not None and date_from is not None and v < date_from:
            raise ValueError("`date_to` must not be earlier than `date_from`.")
        return v


# ---------------------------------------------------------------------------
# Response
# ---------------------------------------------------------------------------

class RecordResponse(BaseModel):
    id: str
    amount: Decimal
    type: RecordType
    category: str
    date: DateType
    notes: str | None
    created_by: UserSummary
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}
