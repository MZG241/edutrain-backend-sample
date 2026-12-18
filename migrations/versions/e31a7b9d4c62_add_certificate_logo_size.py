"""Add configurable certificate logo size."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "e31a7b9d4c62"
down_revision: Union[str, Sequence[str], None] = "d8a1f3c6b742"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "organization_profiles",
        sa.Column(
            "certificate_logo_size",
            sa.Integer(),
            server_default="68",
            nullable=False,
        ),
    )


def downgrade() -> None:
    op.drop_column("organization_profiles", "certificate_logo_size")
