from datetime import datetime
from uuid import UUID
from pydantic import BaseModel, ConfigDict, EmailStr

class TrainerCreate(BaseModel):
    first_name: str
    last_name: str
    user_id: UUID | None = None
    email: EmailStr | None = None
    phone: str | None = None
    specialization: str | None = None
    bio: str | None = None
    is_active: bool = True

class TrainerUpdate(BaseModel):
    first_name: str | None = None
    last_name: str | None = None
    email: EmailStr | None = None
    phone: str | None = None
    specialization: str | None = None
    bio: str | None = None
    is_active: bool | None = None

class TrainerResponse(TrainerCreate):
    id: UUID
    created_at: datetime
    model_config = ConfigDict(from_attributes=True)
