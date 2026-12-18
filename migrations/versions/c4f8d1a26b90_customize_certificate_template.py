"""Add editable certificate template settings."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "c4f8d1a26b90"
down_revision: Union[str, Sequence[str], None] = "9c4e7a12d3f0"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "organization_profiles",
        sa.Column("signature_filename", sa.String(length=100), nullable=True),
    )
    op.add_column(
        "organization_profiles",
        sa.Column(
            "certificate_label",
            sa.String(length=80),
            server_default="CERTIFICAT DE RÉUSSITE",
            nullable=False,
        ),
    )
    op.add_column(
        "organization_profiles",
        sa.Column(
            "certificate_title",
            sa.String(length=100),
            server_default="Certificat de formation",
            nullable=False,
        ),
    )
    op.add_column(
        "organization_profiles",
        sa.Column(
            "certificate_intro",
            sa.String(length=120),
            server_default="Ce certificat est délivré à",
            nullable=False,
        ),
    )
    op.add_column(
        "organization_profiles",
        sa.Column(
            "certificate_completion_text",
            sa.String(length=200),
            server_default="pour avoir suivi et validé la formation",
            nullable=False,
        ),
    )
    op.add_column(
        "organization_profiles",
        sa.Column(
            "certificate_accent_color",
            sa.String(length=7),
            server_default="#df704b",
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("organization_profiles", "certificate_accent_color")
    op.drop_column("organization_profiles", "certificate_completion_text")
    op.drop_column("organization_profiles", "certificate_intro")
    op.drop_column("organization_profiles", "certificate_title")
    op.drop_column("organization_profiles", "certificate_label")
    op.drop_column("organization_profiles", "signature_filename")
