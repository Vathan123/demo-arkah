"""Add GRNs, inventory balances, stock movements and transfers."""
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects import postgresql


revision = "013_stock_inventory_module"
down_revision = "012_add_item_hsn"
branch_labels = None
depends_on = None


def common_columns():
    return [
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def upgrade() -> None:
    op.create_table(
        "grns",
        *common_columns(),
        sa.Column("company_id", sa.Uuid(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("supplier_id", sa.Uuid(), sa.ForeignKey("suppliers.id"), nullable=True),
        sa.Column("grn_date", sa.Date(), nullable=True),
        sa.Column("invoice_value", sa.Numeric(14, 2), nullable=True),
        sa.Column("no_of_items", sa.Integer(), server_default="0", nullable=False),
        sa.Column("status", sa.String(12), server_default="DRAFT", nullable=False),
        sa.Column("idempotency", sa.String(255), nullable=False),
        sa.Column("idempotency_hash", sa.String(64), nullable=False),
        sa.Column("cancel_reason", sa.Text(), nullable=True),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="grns_pkey"),
        sa.UniqueConstraint("company_id", "idempotency", name="uq_grns_company_idempotency"),
        sa.CheckConstraint("status IN ('DRAFT', 'SUBMITTED', 'CANCELLED')", name="ck_grns_status"),
        sa.CheckConstraint("no_of_items >= 0", name="ck_grns_no_of_items_nonnegative"),
    )
    op.create_index("ix_grns_company_id", "grns", ["company_id"])
    op.create_index("ix_grns_company_date", "grns", ["company_id", "grn_date"])

    op.create_table(
        "grn_items",
        *common_columns(),
        sa.Column("grn_id", sa.Uuid(), sa.ForeignKey("grns.id", ondelete="CASCADE"), nullable=False),
        sa.Column("item_id", sa.Uuid(), sa.ForeignKey("items.id"), nullable=True),
        sa.Column("price", sa.Numeric(14, 2), nullable=True),
        sa.Column("qty", sa.Numeric(14, 3), nullable=True),
        sa.Column("facility_breakdown", postgresql.JSONB(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="grn_items_pkey"),
        sa.CheckConstraint("qty IS NULL OR qty > 0", name="ck_grn_items_positive_qty"),
        sa.CheckConstraint("price IS NULL OR price >= 0", name="ck_grn_items_nonnegative_price"),
    )
    op.create_index("ix_grn_items_grn_id", "grn_items", ["grn_id"])

    op.create_table(
        "inventory",
        *common_columns(),
        sa.Column("company_id", sa.Uuid(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("facility_id", sa.Uuid(), sa.ForeignKey("facilities.id"), nullable=False),
        sa.Column("item_id", sa.Uuid(), sa.ForeignKey("items.id"), nullable=False),
        sa.Column("on_hand", sa.Numeric(14, 3), server_default="0", nullable=False),
        sa.PrimaryKeyConstraint("id", name="inventory_pkey"),
        sa.UniqueConstraint(
            "company_id", "facility_id", "item_id", name="uq_inventory_company_facility_item",
        ),
        sa.CheckConstraint("on_hand >= 0", name="ck_inventory_nonnegative_on_hand"),
    )
    op.create_index("ix_inventory_company_id", "inventory", ["company_id"])
    op.create_index("ix_inventory_company_item", "inventory", ["company_id", "item_id"])

    op.create_table(
        "stock_movements",
        *[column for column in common_columns() if column.name != "updated_at"],
        sa.Column("company_id", sa.Uuid(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("facility_id", sa.Uuid(), sa.ForeignKey("facilities.id"), nullable=False),
        sa.Column("item_id", sa.Uuid(), sa.ForeignKey("items.id"), nullable=False),
        sa.Column("movement_type", sa.String(32), nullable=False),
        sa.Column("category", sa.String(3), nullable=False),
        sa.Column("qty_delta", sa.Numeric(14, 3), nullable=False),
        sa.Column("qty_before", sa.Numeric(14, 3), nullable=False),
        sa.Column("qty_after", sa.Numeric(14, 3), nullable=False),
        sa.Column("reference_id", sa.Uuid(), nullable=True),
        sa.Column("reference_type", sa.String(32), nullable=True),
        sa.PrimaryKeyConstraint("id", name="stock_movements_pkey"),
        sa.CheckConstraint("category IN ('IN', 'OUT')", name="ck_stock_movements_category"),
        sa.CheckConstraint("qty_delta <> 0", name="ck_stock_movements_nonzero_delta"),
        sa.CheckConstraint(
            "(category = 'IN' AND qty_delta > 0) OR (category = 'OUT' AND qty_delta < 0)",
            name="ck_stock_movements_category_sign",
        ),
        sa.CheckConstraint("qty_after = qty_before + qty_delta", name="ck_stock_movements_balance_math"),
        sa.CheckConstraint("qty_before >= 0 AND qty_after >= 0", name="ck_stock_movements_nonnegative_balance"),
    )
    op.create_index("ix_stock_movements_company_id", "stock_movements", ["company_id"])
    op.create_index("ix_stock_movements_company_created", "stock_movements", ["company_id", "created_at"])
    op.create_index(
        "ix_stock_movements_company_item_facility", "stock_movements",
        ["company_id", "item_id", "facility_id"],
    )

    op.create_table(
        "stock_adjustments",
        *common_columns(),
        sa.Column("company_id", sa.Uuid(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("facility_id", sa.Uuid(), sa.ForeignKey("facilities.id"), nullable=False),
        sa.Column("adjustment_number", sa.String(32), nullable=False),
        sa.Column("item_id", sa.Uuid(), sa.ForeignKey("items.id"), nullable=False),
        sa.Column("qty_adjusted", sa.Numeric(14, 3), nullable=False),
        sa.Column("qty_before", sa.Numeric(14, 3), nullable=False),
        sa.Column("qty_after", sa.Numeric(14, 3), nullable=False),
        sa.Column("reason", sa.String(200), nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="stock_adjustments_pkey"),
        sa.UniqueConstraint("company_id", "adjustment_number", name="uq_stock_adjustments_company_number"),
        sa.CheckConstraint("qty_adjusted <> 0", name="ck_stock_adjustments_nonzero_delta"),
        sa.CheckConstraint("qty_before >= 0 AND qty_after >= 0", name="ck_stock_adjustments_nonnegative_balance"),
        sa.CheckConstraint("qty_after = qty_before + qty_adjusted", name="ck_stock_adjustments_balance_math"),
    )
    op.create_index("ix_stock_adjustments_company_id", "stock_adjustments", ["company_id"])
    op.create_index(
        "ix_stock_adjustments_company_created", "stock_adjustments", ["company_id", "created_at"],
    )

    op.create_table(
        "transfers",
        *common_columns(),
        sa.Column("company_id", sa.Uuid(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("transfer_number", sa.String(32), nullable=False),
        sa.Column("no_of_items", sa.Integer(), server_default="0", nullable=False),
        sa.Column("status", sa.String(12), server_default="DRAFT", nullable=False),
        sa.Column("notes", sa.Text(), nullable=True),
        sa.PrimaryKeyConstraint("id", name="transfers_pkey"),
        sa.UniqueConstraint("company_id", "transfer_number", name="uq_transfers_company_number"),
        sa.CheckConstraint("status IN ('DRAFT', 'SUBMITTED')", name="ck_transfers_status"),
        sa.CheckConstraint("no_of_items >= 0", name="ck_transfers_no_of_items_nonnegative"),
    )
    op.create_index("ix_transfers_company_id", "transfers", ["company_id"])
    op.create_index("ix_transfers_company_created", "transfers", ["company_id", "created_at"])

    op.create_table(
        "transfer_items",
        *common_columns(),
        sa.Column("transfer_id", sa.Uuid(), sa.ForeignKey("transfers.id", ondelete="CASCADE"), nullable=False),
        sa.Column("item_id", sa.Uuid(), sa.ForeignKey("items.id"), nullable=True),
        sa.Column("from_facility", sa.Uuid(), sa.ForeignKey("facilities.id"), nullable=True),
        sa.Column("to_facility", sa.Uuid(), sa.ForeignKey("facilities.id"), nullable=True),
        sa.Column("qty", sa.Numeric(14, 3), nullable=True),
        sa.PrimaryKeyConstraint("id", name="transfer_items_pkey"),
        sa.UniqueConstraint(
            "transfer_id", "item_id", "from_facility", "to_facility",
            name="uq_transfer_items_transfer_item_facilities",
        ),
        sa.CheckConstraint("qty IS NULL OR qty > 0", name="ck_transfer_items_positive_qty"),
        sa.CheckConstraint("from_facility IS NULL OR to_facility IS NULL OR from_facility <> to_facility",
                           name="ck_transfer_items_distinct_facilities"),
    )
    op.create_index("ix_transfer_items_transfer_id", "transfer_items", ["transfer_id"])

    for table, constraint in (
        ("stock_adjustment_sequences", "uq_stock_adjustment_seq_company_fy"),
        ("transfer_sequences", "uq_transfer_seq_company_fy"),
    ):
        op.create_table(
            table,
            sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
            sa.Column("company_id", sa.Uuid(), sa.ForeignKey("companies.id"), nullable=False),
            sa.Column("financial_year", sa.String(5), nullable=False),
            sa.Column("last_value", sa.BigInteger(), server_default="0", nullable=False),
            sa.PrimaryKeyConstraint("id", name=f"{table}_pkey"),
            sa.UniqueConstraint("company_id", "financial_year", name=constraint),
        )

    op.execute(
        "INSERT INTO permissions (display_name, code) VALUES "
        "('View stock', 'stock.view'), ('Manage stock', 'stock.manage')"
    )


def downgrade() -> None:
    # Stock tables may contain business data; downgrade only on a reviewed environment.
    op.execute(
        "DELETE FROM user_permissions USING permissions "
        "WHERE user_permissions.permission_id = permissions.id "
        "AND permissions.code IN ('stock.view', 'stock.manage')"
    )
    op.execute(
        "DELETE FROM role_default_permissions USING permissions "
        "WHERE role_default_permissions.permission_id = permissions.id "
        "AND permissions.code IN ('stock.view', 'stock.manage')"
    )
    op.execute("DELETE FROM permissions WHERE code IN ('stock.view', 'stock.manage')")
    op.drop_table("transfer_sequences")
    op.drop_table("stock_adjustment_sequences")
    op.drop_table("transfer_items")
    op.drop_table("transfers")
    op.drop_table("stock_adjustments")
    op.drop_table("stock_movements")
    op.drop_table("inventory")
    op.drop_table("grn_items")
    op.drop_table("grns")
