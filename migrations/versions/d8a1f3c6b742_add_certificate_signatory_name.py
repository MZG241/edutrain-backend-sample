"""Add the certificate signatory name."""

from typing import Sequence, Union

import sqlalchemy as sa
from alembic import op


revision: str = "d8a1f3c6b742"
down_revision: Union[str, Sequence[str], None] = "c4f8d1a26b90"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    op.add_column(
        "organization_profiles",
        sa.Column("certificate_signatory_name", sa.String(length=150), nullable=True),
    )


def downgrade() -> None:
    op.drop_column("organization_profiles", "certificate_signatory_name")
