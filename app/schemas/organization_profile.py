from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, EmailStr, Field


class OrganizationProfileUpdate(BaseModel):
    company_name: str | None = Field(default=None, min_length=1, max_length=150)
    description: str | None = Field(default=None, max_length=300)
    address: str | None = Field(default=None, max_length=255)
    email: EmailStr | None = None
    phone: str | None = Field(default=None, max_length=30)
    website: str | None = Field(default=None, max_length=255)
    registration_number: str | None = Field(default=None, max_length=100)
    certificate_label: str | None = Field(default=None, min_length=1, max_length=80)
    certificate_title: str | None = Field(default=None, min_length=1, max_length=100)
    certificate_intro: str | None = Field(default=None, min_length=1, max_length=120)
    certificate_completion_text: str | None = Field(
        default=None,
        min_length=1,
        max_length=200,
    )
    certificate_accent_color: str | None = Field(
        default=None,
        pattern=r"^#[0-9A-Fa-f]{6}$",
    )
    certificate_signatory_name: str | None = Field(
        default=None,
        max_length=150,
    )
    certificate_logo_size: int | None = Field(default=None, ge=40, le=130)


class OrganizationProfileResponse(BaseModel):
    id: UUID | None
    company_name: str
    description: str | None
    address: str | None
    email: str | None
    phone: str | None
    website: str | None
    registration_number: str | None
    logo_url: str | None
    signature_url: str | None
    certificate_label: str
    certificate_title: str
    certificate_intro: str
    certificate_completion_text: str
    certificate_accent_color: str
    certificate_signatory_name: str | None
    certificate_logo_size: int
    updated_at: datetime | None = None

    model_config = ConfigDict(from_attributes=True)
