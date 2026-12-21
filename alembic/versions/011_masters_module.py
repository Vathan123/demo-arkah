"""Add the company-owned masters tables and permissions."""
from alembic import op
import sqlalchemy as sa

revision = "011_masters_module"
down_revision = "010_drop_user_company_id"
branch_labels = None
depends_on = None


def master_columns():
    return [
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), nullable=False),
        sa.Column("company_id", sa.Uuid(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("status", sa.String(8), server_default="active", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
    ]


def contact_columns():
    return [
        sa.Column("phone_number", sa.String(32), nullable=True),
        sa.Column("email", sa.String(), nullable=True),
        sa.Column("pan", sa.String(32), nullable=True),
        sa.Column("gstin", sa.String(32), nullable=True),
        sa.Column("registration_type", sa.String(12), nullable=True),
        sa.Column("address", sa.String(500), nullable=True),
        sa.Column("state", sa.String(), nullable=True),
        sa.Column("pincode", sa.String(), nullable=True),
    ]


def upgrade() -> None:
    op.create_table(
        "customers",
        *master_columns(),
        sa.Column("customer_code", sa.String(32), nullable=True),
        sa.Column("customer_name", sa.String(200), nullable=True),
        *contact_columns(),
        sa.Column("type", sa.String(8), nullable=True),
        sa.PrimaryKeyConstraint("id", name="customers_pkey"),
        sa.CheckConstraint("status IN ('active', 'inactive')", name="ck_customers_status"),
        sa.CheckConstraint("type IN ('lead', 'customer')", name="ck_customers_type"),
        sa.CheckConstraint(
            "registration_type IN ('registered', 'unregistered')",
            name="ck_customers_registration_type",
        ),
    )
    op.create_index("ix_customers_company_id", "customers", ["company_id"])
    op.create_index(
        "uq_customers_company_code", "customers",
        ["company_id", sa.text("lower(customer_code)")], unique=True,
    )
    op.create_index("ix_customers_company_name", "customers", ["company_id", "customer_name"])

    op.create_table(
        "customer_code_sequences",
        sa.Column("company_id", sa.Uuid(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("last_value", sa.BigInteger(), server_default="0", nullable=False),
        sa.PrimaryKeyConstraint("company_id", name="customer_code_sequences_pkey"),
    )

    op.create_table(
        "items",
        *master_columns(),
        sa.Column("item_code", sa.String(64), nullable=True),
        sa.Column("item_name", sa.String(200), nullable=True),
        sa.Column("taxability", sa.Text(), nullable=True),
        sa.Column("gst", sa.Text(), nullable=True),
        sa.Column("type_of_supply", sa.String(7), nullable=True),
        sa.Column("item_type", sa.String(11), nullable=True),
        sa.Column("brand", sa.Text(), nullable=True),
        sa.Column("category", sa.Text(), nullable=True),
        sa.Column("uom", sa.Text(), nullable=True),
        sa.Column("is_stock_item", sa.Boolean(), nullable=True),
        sa.Column("description", sa.Text(), nullable=True),
        sa.Column("image_url", sa.String(2048), nullable=True),
        sa.Column("type", sa.String(4), nullable=True),
        sa.PrimaryKeyConstraint("id", name="items_pkey"),
        sa.CheckConstraint("status IN ('active', 'inactive')", name="ck_items_status"),
        sa.CheckConstraint("type IN ('temp', 'main')", name="ck_items_type"),
        sa.CheckConstraint("item_type IN ('product', 'accessories')", name="ck_items_item_type"),
        sa.CheckConstraint("type_of_supply IN ('service', 'goods')", name="ck_items_supply_type"),
    )
    op.create_index("ix_items_company_id", "items", ["company_id"])
    op.create_index(
        "uq_items_company_code", "items",
        ["company_id", sa.text("lower(item_code)")], unique=True,
    )
    op.create_index("ix_items_company_name", "items", ["company_id", "item_name"])

    op.create_table(
        "suppliers",
        *master_columns(),
        sa.Column("supplier_name", sa.String(200), nullable=True),
        *contact_columns(),
        sa.PrimaryKeyConstraint("id", name="suppliers_pkey"),
        sa.CheckConstraint("status IN ('active', 'inactive')", name="ck_suppliers_status"),
        sa.CheckConstraint(
            "registration_type IN ('registered', 'unregistered')",
            name="ck_suppliers_registration_type",
        ),
    )
    op.create_index("ix_suppliers_company_id", "suppliers", ["company_id"])
    op.create_index("ix_suppliers_company_name", "suppliers", ["company_id", "supplier_name"])

    op.create_table(
        "facilities",
        *master_columns(),
        sa.Column("facility_name", sa.String(200), nullable=True),
        sa.Column("type", sa.String(9), nullable=True),
        sa.Column("address", sa.String(500), nullable=True),
        sa.PrimaryKeyConstraint("id", name="facilities_pkey"),
        sa.CheckConstraint("status IN ('active', 'inactive')", name="ck_facilities_status"),
        sa.CheckConstraint("type IN ('warehouse', 'store')", name="ck_facilities_type"),
    )
    op.create_index("ix_facilities_company_id", "facilities", ["company_id"])
    op.create_index(
        "uq_facilities_company_name", "facilities",
        ["company_id", sa.text("lower(facility_name)")], unique=True,
    )

    op.execute(
        "INSERT INTO permissions (display_name, code) VALUES "
        "('View masters', 'masters.view'), ('Manage masters', 'masters.manage')"
    )


def downgrade() -> None:
    # Downgrading removes Masters data and any user grants for the Masters permissions.
    op.execute(
        "DELETE FROM user_permissions USING permissions "
        "WHERE user_permissions.permission_id = permissions.id "
        "AND permissions.code IN ('masters.view', 'masters.manage')"
    )
    op.execute(
        "DELETE FROM role_default_permissions USING permissions "
        "WHERE role_default_permissions.permission_id = permissions.id "
        "AND permissions.code IN ('masters.view', 'masters.manage')"
    )
    op.execute("DELETE FROM permissions WHERE code IN ('masters.view', 'masters.manage')")
    op.drop_table("facilities")
    op.drop_table("suppliers")
    op.drop_table("items")
    op.drop_table("customer_code_sequences")
    op.drop_table("customers")
