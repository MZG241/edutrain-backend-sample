from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import DateTime, String, Uuid
from sqlalchemy import Integer
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class OrganizationProfile(Base):
    __tablename__ = "organization_profiles"

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)
    company_name: Mapped[str] = mapped_column(
        String(150),
        default="EduTrain",
        nullable=False,
    )
    description: Mapped[str | None] = mapped_column(String(300), nullable=True)
    address: Mapped[str | None] = mapped_column(String(255), nullable=True)
    email: Mapped[str | None] = mapped_column(String(150), nullable=True)
    phone: Mapped[str | None] = mapped_column(String(30), nullable=True)
    website: Mapped[str | None] = mapped_column(String(255), nullable=True)
    registration_number: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )
    logo_filename: Mapped[str | None] = mapped_column(String(100), nullable=True)
    signature_filename: Mapped[str | None] = mapped_column(String(100), nullable=True)
    certificate_label: Mapped[str] = mapped_column(
        String(80),
        default="CERTIFICAT DE RÉUSSITE",
        nullable=False,
    )
    certificate_title: Mapped[str] = mapped_column(
        String(100),
        default="Certificat de formation",
        nullable=False,
    )
    certificate_intro: Mapped[str] = mapped_column(
        String(120),
        default="Ce certificat est délivré à",
        nullable=False,
    )
    certificate_completion_text: Mapped[str] = mapped_column(
        String(200),
        default="pour avoir suivi et validé la formation",
        nullable=False,
    )
    certificate_accent_color: Mapped[str] = mapped_column(
        String(7),
        default="#df704b",
        nullable=False,
    )
    certificate_signatory_name: Mapped[str | None] = mapped_column(
        String(150),
        nullable=True,
    )
    certificate_logo_size: Mapped[int] = mapped_column(
        Integer,
        default=68,
        nullable=False,
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        onupdate=lambda: datetime.now(timezone.utc),
        nullable=False,
    )
