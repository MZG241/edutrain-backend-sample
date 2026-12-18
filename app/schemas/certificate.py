from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, ConfigDict

class CertificateCreate(BaseModel):
    enrollment_id: UUID
    certificate_number: str
    verification_code: str

class CertificateUpdate(BaseModel):
    is_valid: bool | None = None

class CertificateResponse(BaseModel):
    id: UUID
    enrollment_id: UUID
    certificate_number: str
    verification_code: str
    issue_date: datetime
    is_valid: bool
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
