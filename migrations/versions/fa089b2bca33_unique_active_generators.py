"""unique active generators

Revision ID: fa089b2bca33
Revises: e4b2e6437583
Create Date: 2026-12-10 15:55:00.649780

"""
from typing import Sequence, Union

from alembic import op
import sqlalchemy as sa


# revision identifiers, used by Alembic.
revision: str = 'fa089b2bca33'
down_revision: Union[str, Sequence[str], None] = 'e4b2e6437583'
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    """Upgrade schema."""
    pass


def downgrade() -> None:
    """Downgrade schema."""
    pass
