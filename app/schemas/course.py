from datetime import datetime
from decimal import Decimal
from uuid import UUID
from pydantic import BaseModel, ConfigDict, Field

class CourseBase(BaseModel):
    title: str
    code: str
    description: str | None = None
    duration_hours: int = Field(default=0, ge=0)
    duration_months: int | None = Field(default=None, ge=1, le=120)
    price: Decimal = Decimal("0")
    is_active: bool = True

class CourseCreate(BaseModel):
    title: str = Field(max_length=150)
    description: str | None = None
    duration_hours: int = Field(default=0, ge=0)
    duration_months: int | None = Field(default=None, ge=1, le=120)
    price: Decimal = Decimal("0")
    is_active: bool = True

class CourseUpdate(BaseModel):
    title: str | None = None
    slug: str | None = None
    code: str | None = None
    description: str | None = None
    duration_hours: int | None = Field(default=None, ge=0)
    duration_months: int | None = Field(default=None, ge=1, le=120)
    price: Decimal | None = None
    is_active: bool | None = None

class CourseResponse(CourseBase):
    id: UUID
    slug: str
    thumbnail_url: str | None = None
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
