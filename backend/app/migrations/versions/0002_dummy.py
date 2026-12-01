"""Exercise a safe version-only upgrade.

Revision ID: 0002_dummy
Revises: 0001_initial
"""

from alembic import op
import sqlalchemy as sa

revision = "0002_dummy"
down_revision = "0001_initial"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute(
        sa.text("UPDATE app_meta SET value = '2' WHERE key = 'schema_version'")
    )


def downgrade() -> None:
    op.execute(
        sa.text("UPDATE app_meta SET value = '1' WHERE key = 'schema_version'")
    )
