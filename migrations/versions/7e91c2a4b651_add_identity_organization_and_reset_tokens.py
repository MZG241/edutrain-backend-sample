"""Add student identity, organization profile and password reset tokens.

Revision ID: 7e91c2a4b651
Revises: 35d41bdb2d34
Create Date: 2026-12-17
"""

from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


revision: str = "7e91c2a4b651"
down_revision: Union[str, Sequence[str], None] = "35d41bdb2d34"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "courses",
        sa.Column("duration_months", sa.Integer(), nullable=True),
    )
    op.create_check_constraint(
        "ck_courses_duration_months",
        "courses",
        "duration_months IS NULL OR duration_months BETWEEN 1 AND 120",
    )
    op.add_column(
        "courses",
        sa.Column("thumbnail_filename", sa.String(length=100), nullable=True),
    )

    op.add_column(
        "students",
        sa.Column("identity_document_type", sa.String(length=30), nullable=True),
    )
    op.add_column(
        "students",
        sa.Column("identity_document_number", sa.String(length=100), nullable=True),
    )
    op.create_check_constraint(
        "ck_students_identity_document_type",
        "students",
        "identity_document_type IS NULL OR identity_document_type IN "
        "('national_id', 'passport', 'driver_license', 'other')",
    )
    op.create_unique_constraint(
        "uq_students_identity_document",
        "students",
        ["identity_document_type", "identity_document_number"],
    )
    op.add_column(
        "students",
        sa.Column("education_level", sa.String(length=30), nullable=True),
    )
    op.create_check_constraint(
        "ck_students_education_level",
        "students",
        "education_level IS NULL OR education_level IN "
        "('bepc', 'baccalaureate', 'bachelor', 'master', 'phd', 'other')",
    )

    op.create_table(
        "organization_profiles",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "company_name",
            sa.String(length=150),
            server_default="EduTrain",
            nullable=False,
        ),
        sa.Column("description", sa.String(length=300), nullable=True),
        sa.Column("address", sa.String(length=255), nullable=True),
        sa.Column("email", sa.String(length=150), nullable=True),
        sa.Column("phone", sa.String(length=30), nullable=True),
        sa.Column("website", sa.String(length=255), nullable=True),
        sa.Column("registration_number", sa.String(length=100), nullable=True),
        sa.Column("logo_filename", sa.String(length=100), nullable=True),
        sa.Column(
            "updated_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )

    op.create_table(
        "password_reset_tokens",
        sa.Column("id", sa.Integer(), primary_key=True),
        sa.Column(
            "user_id",
            sa.Integer(),
            sa.ForeignKey("users.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("token_hash", sa.String(length=64), nullable=False),
        sa.Column("expires_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("used_at", sa.DateTime(timezone=True), nullable=True),
        sa.Column(
            "created_at",
            sa.DateTime(timezone=True),
            server_default=sa.func.now(),
            nullable=False,
        ),
    )
    op.create_index(
        "ix_password_reset_tokens_user_id",
        "password_reset_tokens",
        ["user_id"],
    )
    op.create_index(
        "ix_password_reset_tokens_token_hash",
        "password_reset_tokens",
        ["token_hash"],
        unique=True,
    )


def downgrade() -> None:
    op.drop_index("ix_password_reset_tokens_token_hash", table_name="password_reset_tokens")
    op.drop_index("ix_password_reset_tokens_user_id", table_name="password_reset_tokens")
    op.drop_table("password_reset_tokens")
    op.drop_table("organization_profiles")
    op.drop_constraint("uq_students_identity_document", "students", type_="unique")
    op.drop_constraint("ck_students_identity_document_type", "students", type_="check")
    op.drop_constraint("ck_students_education_level", "students", type_="check")
    op.drop_column("students", "education_level")
    op.drop_column("students", "identity_document_number")
    op.drop_column("students", "identity_document_type")
    op.drop_column("courses", "thumbnail_filename")
    op.drop_constraint("ck_courses_duration_months", "courses", type_="check")
    op.drop_column("courses", "duration_months")
