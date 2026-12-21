"""Add optional HSN to items."""
from alembic import op
import sqlalchemy as sa


revision = "012_add_item_hsn"
down_revision = "011_masters_module"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("items", sa.Column("hsn", sa.String(), nullable=True))


def downgrade() -> None:
    op.drop_column("items", "hsn")
