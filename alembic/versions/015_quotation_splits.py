"""Store optional quantity allocations for quotation items."""

from alembic import op
import sqlalchemy as sa

revision = "015_quotation_splits"
down_revision = "014_enquiries_and_quotations"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "quotation_splits",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column(
            "quotation_item_id",
            sa.Uuid(),
            sa.ForeignKey("quotation_items.id", ondelete="CASCADE"),
            nullable=False,
        ),
        sa.Column("split_key", sa.String(100), nullable=False),
        sa.Column("qty", sa.Numeric(15, 3), nullable=False),
        sa.UniqueConstraint("quotation_item_id", "split_key", name="uq_quotation_split_key"),
        sa.CheckConstraint("qty > 0", name="ck_quotation_split_positive_qty"),
    )
    op.create_index(
        "ix_quotation_splits_quotation_item_id", "quotation_splits", ["quotation_item_id"]
    )


def downgrade() -> None:
    op.drop_table("quotation_splits")
