"""unique active generators

Revision ID: fa089b2bca33
Revises: e4b2e6437583
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "fa089b2bca33"
down_revision: str | Sequence[str] | None = "e4b2e6437583"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add a unique index for active generator names."""
    op.create_index(
        "uq_generators_active_portal_name_ci",
        "generators",
        ["portal_id", sa.text("lower(name)")],
        unique=True,
        postgresql_where=sa.text("is_deleted = false"),
        sqlite_where=sa.text("is_deleted = 0"),
    )


def downgrade() -> None:
    """Remove the unique index."""
    op.drop_index(
        "uq_generators_active_portal_name_ci",
        table_name="generators",
    )
