from datetime import datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field, field_validator

StudentDocumentType = Literal["national_id", "passport", "driver_license", "other"]
EducationLevel = Literal[
    "bepc",
    "baccalaureate",
    "bachelor",
    "master",
    "phd",
    "other",
]


class StudentBase(BaseModel):
    student_number: str
    first_name: str
    last_name: str
    email: EmailStr | None = None
    phone: str | None = None
    address: str | None = None
    identity_document_type: StudentDocumentType | None = None
    identity_document_number: str | None = None
    education_level: EducationLevel | None = None
    is_active: bool = True


class StudentCreate(StudentBase):
    identity_document_type: StudentDocumentType
    identity_document_number: str = Field(min_length=2, max_length=100)

    @field_validator("identity_document_number")
    @classmethod
    def normalize_identity_document_number(cls, value: str) -> str:
        normalized = value.strip().upper()
        if not normalized:
            raise ValueError("Le numéro de pièce d’identité est requis.")
        return normalized


class StudentRegistrationCreate(StudentCreate):
    course_id: UUID


class StudentUpdate(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    address: str | None = None
    identity_document_type: StudentDocumentType | None = None
    identity_document_number: str | None = Field(default=None, min_length=2, max_length=100)
    education_level: EducationLevel | None = None
    is_active: bool | None = None

    @field_validator("identity_document_number")
    @classmethod
    def normalize_identity_document_number(cls, value: str | None) -> str | None:
        if value is None:
            return None
        normalized = value.strip().upper()
        if not normalized:
            raise ValueError("Le numéro de pièce d’identité ne peut pas être vide.")
        return normalized


class StudentResponse(StudentBase):
    id: UUID
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
