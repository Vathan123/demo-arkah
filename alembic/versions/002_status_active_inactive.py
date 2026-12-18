"""Convert boolean statuses to active/inactive strings."""
from alembic import op
import sqlalchemy as sa

revision = "002_status_active_inactive"
down_revision = "001_adding_initial_tables"
branch_labels = None
depends_on = None

TABLES = ("companies", "roles", "permissions", "users")


def upgrade():
    for table in TABLES:
        op.alter_column(table, "status", server_default=None)
        op.alter_column(table, "status", type_=sa.String(8),
                        postgresql_using="CASE WHEN status THEN 'active' ELSE 'inactive' END",
                        existing_nullable=False)
        op.alter_column(table, "status", server_default="active")
        op.create_check_constraint(f"ck_{table}_status", table, "status IN ('active', 'inactive')")


def downgrade():
    for table in reversed(TABLES):
        op.drop_constraint(f"ck_{table}_status", table, type_="check")
        op.alter_column(table, "status", server_default=None)
        op.alter_column(table, "status", type_=sa.Boolean(),
                        postgresql_using="(status = 'active')", existing_nullable=False)
        op.alter_column(table, "status", server_default=sa.true())
