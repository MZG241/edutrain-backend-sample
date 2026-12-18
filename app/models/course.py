
from datetime import datetime, timezone
from uuid import UUID, uuid4

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Index,
    Integer,
    Numeric,
    String,
    Text,
    Uuid,
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base
from app.core.config import settings


class Course(Base):
    __tablename__ = "courses"
    __table_args__ = (
        CheckConstraint(
            "duration_months IS NULL OR duration_months BETWEEN 1 AND 120",
            name="ck_courses_duration_months",
        ),
        Index("ix_courses_is_active", "is_active"),
        Index("ix_courses_created_at", "created_at"),
    )

    id: Mapped[UUID] = mapped_column(Uuid(as_uuid=True), primary_key=True, default=uuid4)

    title: Mapped[str] = mapped_column(
        String(150),
        nullable=False
    )

    slug: Mapped[str] = mapped_column(
        String(180),
        unique=True,
        index=True,
        nullable=False
    )

    code: Mapped[str] = mapped_column(
        String(30),
        unique=True,
        index=True,
        nullable=False
    )

    description: Mapped[str | None] = mapped_column(
        Text,
        nullable=True
    )

    duration_hours: Mapped[int] = mapped_column(
        Integer,
        nullable=False
    )

    duration_months: Mapped[int | None] = mapped_column(
        Integer,
        nullable=True,
    )

    thumbnail_filename: Mapped[str | None] = mapped_column(
        String(100),
        nullable=True,
    )

    price: Mapped[float] = mapped_column(
        Numeric(10, 2),
        default=0,
        nullable=False
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        nullable=False
    )

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        default=lambda: datetime.now(timezone.utc),
        nullable=False
    )

    @property
    def thumbnail_url(self) -> str | None:
        if not self.thumbnail_filename:
            return None
        return (
            f"{settings.PUBLIC_BASE_URL.rstrip('/')}/uploads/"
            f"{self.thumbnail_filename}"
        )
