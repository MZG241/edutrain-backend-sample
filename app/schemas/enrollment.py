from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator


class PublicEnrollmentRequest(BaseModel):
    course_slug: str = Field(min_length=1, max_length=180)
    first_name: str = Field(min_length=1, max_length=100)
    last_name: str = Field(min_length=1, max_length=100)
    email: EmailStr
    phone: str | None = Field(default=None, max_length=30)
    education_level: Literal[
        "bepc",
        "baccalaureate",
        "bachelor",
        "master",
        "phd",
        "other",
    ]

    @field_validator("first_name", "last_name", "phone")
    @classmethod
    def strip_text(cls, value):
        cleaned = value.strip() if value else value
        if cleaned == "":
            raise ValueError("Ce champ ne peut pas être vide.")
        return cleaned


class PublicEnrollmentResponse(BaseModel):
    request_number: str
    status: str
    message: str

class EnrollmentCreate(BaseModel):
    student_id: UUID
    course_id: UUID
    status: str = "pending"

class EnrollmentUpdate(BaseModel):
    status: str | None = None

class EnrollmentResponse(BaseModel):
    id: UUID
    student_id: UUID
    course_id: UUID
    request_number: str
    enrollment_date: datetime
    status: str
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
