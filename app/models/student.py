
from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import CheckConstraint, DateTime, Index, String, UniqueConstraint, Uuid
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class Student(Base):
    __tablename__ = "students"
    __table_args__ = (
        CheckConstraint(
            "identity_document_type IS NULL OR identity_document_type IN "
            "('national_id', 'passport', 'driver_license', 'other')",
            name="ck_students_identity_document_type",
        ),
        CheckConstraint(
            "education_level IS NULL OR education_level IN "
            "('bepc', 'baccalaureate', 'bachelor', 'master', 'phd', 'other')",
            name="ck_students_education_level",
        ),
        UniqueConstraint(
            "identity_document_type",
            "identity_document_number",
            name="uq_students_identity_document",
        ),
        Index("ix_students_is_active", "is_active"),
        Index("ix_students_created_at", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)

    student_number: Mapped[str] = mapped_column(
        String(30),
        unique=True,
        index=True,
        nullable=False
    )

    first_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    last_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False
    )

    email: Mapped[str | None] = mapped_column(
        String(150),
        unique=True,
        nullable=True
    )

    phone: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True
    )

    address: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True
    )

    identity_document_type: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    identity_document_number: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    education_level: Mapped[str | None] = mapped_column(
        String(30),
        nullable=True,
    )

    is_active: Mapped[bool] = mapped_column(
        default=True,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )
