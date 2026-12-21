"""Add references, enquiries, quotation lines and durable extraction jobs manually."""

from alembic import op
import sqlalchemy as sa

revision = "014_enquiries_and_quotations"
down_revision = "013_stock_inventory_module"
branch_labels = None
depends_on = None


def audit():
    return [
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        sa.Column("created_by", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("updated_by", sa.Uuid(), sa.ForeignKey("users.id")),
        sa.Column(
            "created_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
        sa.Column(
            "updated_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()
        ),
    ]


def company():
    return sa.Column("company_id", sa.Uuid(), sa.ForeignKey("companies.id"), nullable=False)


def upgrade():
    op.create_table(
        "sales_references",
        *audit(),
        company(),
        sa.Column("ref_name", sa.String(50), nullable=False),
        sa.Column("customer_id", sa.Uuid(), sa.ForeignKey("customers.id"), nullable=False),
        sa.Column("sales_executive_id", sa.Uuid(), sa.ForeignKey("users.id"), nullable=False),
        sa.Column("is_credit", sa.Boolean(), nullable=False, server_default="false"),
        sa.Column("mobile_no", sa.String(32)),
        sa.Column("status", sa.String(20), nullable=False, server_default="active"),
        sa.Column("stage", sa.String(30), nullable=False),
        sa.UniqueConstraint("company_id", "ref_name", name="uq_sales_reference_number"),
        sa.UniqueConstraint("company_id", "id", name="uq_sales_reference_company_id"),
        sa.CheckConstraint(
            "status IN ('active', 'cancelled', 'completed')", name="ck_reference_status"
        ),
    )
    op.create_table(
        "reference_backups",
        sa.Column(
            "reference_id", sa.Uuid(), sa.ForeignKey("sales_references.id"), primary_key=True
        ),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("position", sa.Integer(), nullable=False),
        sa.UniqueConstraint("reference_id", "position", name="uq_reference_backup_position"),
    )
    op.create_table(
        "sales_number_sequences",
        sa.Column("id", sa.Uuid(), primary_key=True, server_default=sa.text("gen_random_uuid()")),
        company(),
        sa.Column("financial_year", sa.String(5), nullable=False),
        sa.Column("kind", sa.String(3), nullable=False),
        sa.Column("last_value", sa.Integer(), nullable=False),
        sa.UniqueConstraint("company_id", "financial_year", "kind", name="uq_sales_sequence"),
    )
    op.create_table(
        "enquiries",
        *audit(),
        company(),
        sa.Column("ref_id", sa.Uuid(), sa.ForeignKey("sales_references.id"), nullable=False),
        sa.Column("enquiry_no", sa.String(50), nullable=False),
        sa.Column("enquiry_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("reason", sa.Text()),
        sa.UniqueConstraint("company_id", "enquiry_no", name="uq_enquiry_number"),
        sa.UniqueConstraint("company_id", "id", name="uq_enquiry_company_id"),
        sa.CheckConstraint("status IN ('draft','submitted','cancelled')", name="ck_enquiry_status"),
        sa.ForeignKeyConstraint(
            ["company_id", "ref_id"],
            ["sales_references.company_id", "sales_references.id"],
            name="fk_enquiry_company_reference",
        ),
    )
    op.create_table(
        "extractions",
        *audit(),
        company(),
        sa.Column("enquiry_id", sa.Uuid(), sa.ForeignKey("enquiries.id"), nullable=False),
        sa.Column("sequence_number", sa.Integer(), nullable=False),
        sa.Column("filename", sa.String(255), nullable=False),
        sa.Column("content_type", sa.String(100), nullable=False),
        sa.Column("size_bytes", sa.Integer(), nullable=False),
        sa.Column("object_key", sa.Text(), nullable=False),
        sa.Column("file_url", sa.Text(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="pending"),
        sa.Column("attempt_count", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("cycle_attempts", sa.Integer(), nullable=False, server_default="0"),
        sa.Column("next_attempt_at", sa.DateTime(timezone=True)),
        sa.Column("last_error", sa.Text()),
        sa.Column("lease_token", sa.Uuid()),
        sa.Column("lease_expires_at", sa.DateTime(timezone=True)),
        sa.Column("started_at", sa.DateTime(timezone=True)),
        sa.Column("completed_at", sa.DateTime(timezone=True)),
        sa.UniqueConstraint("enquiry_id", "sequence_number", name="uq_extraction_sequence"),
        sa.CheckConstraint(
            "status IN ('pending','processing','completed','failed')", name="ck_extraction_status"
        ),
        sa.CheckConstraint(
            "attempt_count >= 0 AND cycle_attempts BETWEEN 0 AND 3", name="ck_extraction_attempts"
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "enquiry_id"],
            ["enquiries.company_id", "enquiries.id"],
            name="fk_extraction_company_enquiry",
        ),
    )
    op.create_table(
        "enquiry_items",
        *audit(),
        sa.Column("enquiry_id", sa.Uuid(), sa.ForeignKey("enquiries.id"), nullable=False),
        sa.Column("item_id", sa.Uuid(), sa.ForeignKey("items.id")),
        sa.Column("extraction_id", sa.Uuid(), sa.ForeignKey("extractions.id")),
        sa.Column("extraction_line_number", sa.Integer()),
        sa.Column("extracted_item_name", sa.Text()),
        sa.Column("extracted_item_code", sa.Text()),
        sa.Column("extracted_qty", sa.Numeric(15, 3)),
        sa.Column("qty", sa.Numeric(15, 3)),
        sa.Column("match_status", sa.String(20), nullable=False),
        sa.Column("line_number", sa.Integer(), nullable=False),
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.UniqueConstraint("enquiry_id", "line_number", name="uq_enquiry_line"),
        sa.UniqueConstraint("extraction_id", "extraction_line_number", name="uq_extraction_line"),
        sa.CheckConstraint("line_number > 0", name="ck_enquiry_line_number"),
        sa.CheckConstraint("qty IS NULL OR qty > 0", name="ck_enquiry_line_qty"),
    )
    op.create_table(
        "quotations",
        *audit(),
        company(),
        sa.Column("ref_id", sa.Uuid(), sa.ForeignKey("sales_references.id"), nullable=False),
        sa.Column("enquiry_id", sa.Uuid(), sa.ForeignKey("enquiries.id")),
        sa.Column("quotation_no", sa.String(50), nullable=False),
        sa.Column("quotation_date", sa.Date(), nullable=False),
        sa.Column("status", sa.String(20), nullable=False, server_default="draft"),
        sa.Column("reason", sa.Text()),
        *[
            sa.Column(name, sa.Numeric(18, 2), nullable=False, server_default="0")
            for name in (
                "subtotal",
                "discount_amount",
                "taxable_amount",
                "tax_amount",
                "order_value",
            )
        ],
        sa.UniqueConstraint("company_id", "quotation_no", name="uq_quotation_number"),
        sa.UniqueConstraint("enquiry_id", name="uq_quotation_enquiry"),
        sa.CheckConstraint(
            "status IN ('draft','submitted','cancelled')", name="ck_quotation_status"
        ),
        sa.CheckConstraint(
            "discount_amount >= 0 AND discount_amount <= subtotal", name="ck_quotation_discount"
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "ref_id"],
            ["sales_references.company_id", "sales_references.id"],
            name="fk_quotation_company_reference",
        ),
        sa.ForeignKeyConstraint(
            ["company_id", "enquiry_id"],
            ["enquiries.company_id", "enquiries.id"],
            name="fk_quotation_company_enquiry",
        ),
    )
    op.create_table(
        "quotation_items",
        *audit(),
        sa.Column("quotation_id", sa.Uuid(), sa.ForeignKey("quotations.id"), nullable=False),
        sa.Column("item_id", sa.Uuid(), sa.ForeignKey("items.id"), nullable=False),
        sa.Column("qty", sa.Numeric(15, 3), nullable=False),
        sa.Column("price", sa.Numeric(18, 2)),
        sa.Column("line_number", sa.Integer(), nullable=False),
        sa.Column("amount", sa.Numeric(18, 2), nullable=False),
        sa.Column("gst_rate", sa.Numeric(7, 4)),
        *[
            sa.Column(name, sa.Numeric(18, 2), nullable=False, server_default="0")
            for name in ("discount_amount", "taxable_amount", "tax_amount")
        ],
        sa.Column("is_deleted", sa.Boolean(), nullable=False, server_default="false"),
        sa.UniqueConstraint("quotation_id", "line_number", name="uq_quotation_line"),
        sa.CheckConstraint("line_number > 0 AND qty > 0", name="ck_quotation_line_qty"),
        sa.CheckConstraint("price IS NULL OR price >= 0", name="ck_quotation_line_price"),
    )
    for table, columns in {
        "sales_references": ["company_id", "customer_id", "sales_executive_id"],
        "enquiries": ["company_id", "ref_id"],
        "extractions": ["company_id", "enquiry_id", "status"],
        "enquiry_items": ["enquiry_id"],
        "quotations": ["company_id", "ref_id"],
        "quotation_items": ["quotation_id"],
    }.items():
        for column in columns:
            op.create_index(f"ix_{table}_{column}", table, [column])


def downgrade():
    for table in (
        "quotation_items",
        "quotations",
        "enquiry_items",
        "extractions",
        "enquiries",
        "sales_number_sequences",
        "reference_backups",
        "sales_references",
    ):
        op.drop_table(table)
