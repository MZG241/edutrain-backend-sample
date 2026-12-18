"""Convert application identifiers to UUIDs and add public request codes.

Revision ID: 9c4e7a12d3f0
Revises: 7e91c2a4b651
"""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql


revision: str = "9c4e7a12d3f0"
down_revision: Union[str, Sequence[str], None] = "7e91c2a4b651"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


TABLES = (
    "users",
    "students",
    "trainers",
    "courses",
    "enrollments",
    "certificates",
    "organization_profiles",
    "password_reset_tokens",
)

FOREIGN_KEYS = (
    ("trainers", "user_id", "users", True, None),
    ("enrollments", "student_id", "students", False, None),
    ("enrollments", "course_id", "courses", False, None),
    ("certificates", "enrollment_id", "enrollments", False, None),
    ("password_reset_tokens", "user_id", "users", False, "CASCADE"),
)

PRIMARY_KEY_CONSTRAINTS = {
    table: f"{table}_pkey"
    for table in TABLES
}

FOREIGN_KEY_CONSTRAINTS = (
    ("trainers_user_id_fkey", "trainers"),
    ("enrollments_student_id_fkey", "enrollments"),
    ("enrollments_course_id_fkey", "enrollments"),
    ("certificates_enrollment_id_fkey", "certificates"),
    ("password_reset_tokens_user_id_fkey", "password_reset_tokens"),
)

LEGACY_ID_INDEXES = (
    ("users", "ix_users_id"),
    ("students", "ix_students_id"),
    ("trainers", "ix_trainers_id"),
    ("courses", "ix_courses_id"),
    ("enrollments", "ix_enrollments_id"),
    ("certificates", "ix_certificates_id"),
)

NEW_INDEXES = (
    ("students", "ix_students_is_active", ("is_active",)),
    ("students", "ix_students_created_at", ("created_at",)),
    ("trainers", "ix_trainers_is_active", ("is_active",)),
    ("trainers", "ix_trainers_created_at", ("created_at",)),
    ("courses", "ix_courses_is_active", ("is_active",)),
    ("courses", "ix_courses_created_at", ("created_at",)),
    ("enrollments", "ix_enrollments_student_id", ("student_id",)),
    ("enrollments", "ix_enrollments_course_id", ("course_id",)),
    ("enrollments", "ix_enrollments_status", ("status",)),
    ("enrollments", "ix_enrollments_created_at", ("created_at",)),
    ("certificates", "ix_certificates_is_valid", ("is_valid",)),
    ("certificates", "ix_certificates_created_at", ("created_at",)),
)


def _fill_new_ids(column_type: sa.types.TypeEngine, *, to_uuid: bool) -> None:
    for table in TABLES:
        op.add_column(table, sa.Column("id_new", column_type, nullable=True))
        if to_uuid:
            op.execute(
                sa.text(f'UPDATE "{table}" SET id_new = gen_random_uuid()')
            )
        else:
            op.execute(
                sa.text(
                    f"""
                    WITH numbered AS (
                        SELECT id, row_number() OVER (ORDER BY id)::integer AS new_id
                        FROM "{table}"
                    )
                    UPDATE "{table}" AS target
                    SET id_new = numbered.new_id
                    FROM numbered
                    WHERE target.id = numbered.id
                    """
                )
            )

    for table, column, parent_table, *_ in FOREIGN_KEYS:
        op.add_column(
            table,
            sa.Column(f"{column}_new", column_type, nullable=True),
        )
        op.execute(
            sa.text(
                f"""
                UPDATE "{table}" AS child
                SET "{column}_new" = parent.id_new
                FROM "{parent_table}" AS parent
                WHERE child."{column}" = parent.id
                """
            )
        )


def _drop_key_constraints(*, has_legacy_id_indexes: bool) -> None:
    for constraint_name, table in FOREIGN_KEY_CONSTRAINTS:
        op.drop_constraint(constraint_name, table, type_="foreignkey")

    for constraint_name, table in (
        ("trainers_user_id_key", "trainers"),
        ("uq_student_course", "enrollments"),
        ("certificates_enrollment_id_key", "certificates"),
    ):
        op.drop_constraint(constraint_name, table, type_="unique")

    if has_legacy_id_indexes:
        for table, index_name in LEGACY_ID_INDEXES:
            op.drop_index(index_name, table_name=table)
    op.drop_index(
        "ix_password_reset_tokens_user_id",
        table_name="password_reset_tokens",
    )

    for table, constraint_name in PRIMARY_KEY_CONSTRAINTS.items():
        op.drop_constraint(constraint_name, table, type_="primary")


def _replace_key_columns(
    column_type: sa.types.TypeEngine,
    *,
    has_legacy_id_indexes: bool,
) -> None:
    _drop_key_constraints(has_legacy_id_indexes=has_legacy_id_indexes)

    for table in TABLES:
        op.drop_column(table, "id")
    for table, column, *_ in FOREIGN_KEYS:
        op.drop_column(table, column)

    for table in TABLES:
        op.alter_column(
            table,
            "id_new",
            new_column_name="id",
            existing_type=column_type,
            nullable=False,
        )
    for table, column, _, nullable, _ in FOREIGN_KEYS:
        op.alter_column(
            table,
            f"{column}_new",
            new_column_name=column,
            existing_type=column_type,
            nullable=nullable,
        )

    for table, constraint_name in PRIMARY_KEY_CONSTRAINTS.items():
        op.create_primary_key(constraint_name, table, ["id"])

    for constraint_name, table, parent_table, column, ondelete in (
        ("trainers_user_id_fkey", "trainers", "users", "user_id", None),
        ("enrollments_student_id_fkey", "enrollments", "students", "student_id", None),
        ("enrollments_course_id_fkey", "enrollments", "courses", "course_id", None),
        ("certificates_enrollment_id_fkey", "certificates", "enrollments", "enrollment_id", None),
        (
            "password_reset_tokens_user_id_fkey",
            "password_reset_tokens",
            "users",
            "user_id",
            "CASCADE",
        ),
    ):
        op.create_foreign_key(
            constraint_name,
            table,
            parent_table,
            [column],
            ["id"],
            ondelete=ondelete,
        )

    op.create_unique_constraint("trainers_user_id_key", "trainers", ["user_id"])
    op.create_unique_constraint(
        "uq_student_course",
        "enrollments",
        ["student_id", "course_id"],
    )
    op.create_unique_constraint(
        "certificates_enrollment_id_key",
        "certificates",
        ["enrollment_id"],
    )


def upgrade() -> None:
    uuid_type = postgresql.UUID(as_uuid=True)
    _fill_new_ids(uuid_type, to_uuid=True)

    op.add_column(
        "enrollments",
        sa.Column("request_number", sa.String(length=36), nullable=True),
    )
    op.execute(
        sa.text(
            """
            UPDATE enrollments
            SET request_number = 'DMD-' || upper(replace(gen_random_uuid()::text, '-', ''))
            """
        )
    )

    _replace_key_columns(uuid_type, has_legacy_id_indexes=True)
    op.alter_column("enrollments", "request_number", nullable=False)
    op.create_unique_constraint(
        "uq_enrollments_request_number",
        "enrollments",
        ["request_number"],
    )

    for table, index_name, columns in NEW_INDEXES:
        op.create_index(index_name, table, list(columns), unique=False)
    op.create_index(
        "ix_password_reset_tokens_user_id",
        "password_reset_tokens",
        ["user_id"],
        unique=False,
    )


def downgrade() -> None:
    for table, index_name, _ in NEW_INDEXES:
        op.drop_index(index_name, table_name=table)
    op.drop_index(
        "ix_password_reset_tokens_user_id",
        table_name="password_reset_tokens",
    )
    op.drop_constraint(
        "uq_enrollments_request_number",
        "enrollments",
        type_="unique",
    )
    op.drop_column("enrollments", "request_number")

    _fill_new_ids(sa.Integer(), to_uuid=False)
    _replace_key_columns(sa.Integer(), has_legacy_id_indexes=False)

    for table in TABLES:
        sequence_name = f"{table}_id_seq"
        op.execute(
            sa.text(
                f'CREATE SEQUENCE "{sequence_name}" OWNED BY "{table}".id'
            )
        )
        op.execute(
            sa.text(
                f"""
                SELECT setval(
                    '"{sequence_name}"',
                    COALESCE((SELECT MAX(id) FROM "{table}"), 0) + 1,
                    false
                )
                """
            )
        )
        op.alter_column(
            table,
            "id",
            server_default=sa.text(f"nextval('\"{sequence_name}\"'::regclass)"),
        )
    for table, index_name in LEGACY_ID_INDEXES:
        op.create_index(index_name, table, ["id"], unique=False)
    op.create_index(
        "ix_password_reset_tokens_user_id",
        "password_reset_tokens",
        ["user_id"],
        unique=False,
    )
