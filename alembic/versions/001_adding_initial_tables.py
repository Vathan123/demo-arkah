"""Create access-control tables and seed the initial company and role."""
from alembic import op
import sqlalchemy as sa

revision = "001_adding_initial_tables"
down_revision = None
branch_labels = None
depends_on = None


def upgrade():
    op.create_table("companies", sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("company_name", sa.String(200), nullable=False),
        sa.Column("phone_number", sa.String(32)), sa.Column("address", sa.String(500)),
        sa.Column("gstin", sa.String(32)), sa.Column("pan", sa.String(32)),
        sa.Column("status", sa.Boolean, nullable=False, server_default=sa.true()))
    op.create_table("roles", sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("role_name", sa.String(100), nullable=False, unique=True),
        sa.Column("status", sa.Boolean, nullable=False, server_default=sa.true()))
    op.create_table("permissions", sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("display_name", sa.String(200), nullable=False),
        sa.Column("code", sa.String(100), nullable=False, unique=True),
        sa.Column("is_visible", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("status", sa.Boolean, nullable=False, server_default=sa.true()))
    op.create_table("role_superiors", sa.Column("role_id", sa.Integer, sa.ForeignKey("roles.id"), primary_key=True),
        sa.Column("superior_role_id", sa.Integer, sa.ForeignKey("roles.id"), primary_key=True))
    op.create_table("users", sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("company_id", sa.Integer, sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("user_id", sa.String(100), nullable=False), sa.Column("name", sa.String(200), nullable=False),
        sa.Column("password_hash", sa.String(255), nullable=False),
        sa.Column("role_id", sa.Integer, sa.ForeignKey("roles.id"), nullable=False),
        sa.Column("status", sa.Boolean, nullable=False, server_default=sa.true()),
        sa.Column("phone_number", sa.String(32)), sa.Column("profile_url", sa.String(2048)),
        sa.Column("token_version", sa.Integer, nullable=False, server_default="0"),
        sa.UniqueConstraint("company_id", "user_id"))
    op.create_index("ix_users_company_id", "users", ["company_id"])
    op.create_table("user_permissions", sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), primary_key=True),
        sa.Column("permission_id", sa.Integer, sa.ForeignKey("permissions.id"), primary_key=True))
    op.create_table("login_events", sa.Column("id", sa.Integer, primary_key=True),
        sa.Column("user_id", sa.Integer, sa.ForeignKey("users.id"), nullable=False),
        sa.Column("company_id", sa.Integer, sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("login_at", sa.DateTime(timezone=True), nullable=False, server_default=sa.func.now()))
    op.create_index("ix_login_events_user_id", "login_events", ["user_id"])
    op.create_index("ix_login_events_company_id", "login_events", ["company_id"])
    op.create_table("login_limits", sa.Column("key", sa.String(128), primary_key=True),
        sa.Column("count", sa.Integer, nullable=False, server_default="0"),
        sa.Column("window_start", sa.DateTime(timezone=True), nullable=False),
        sa.Column("blocked_until", sa.DateTime(timezone=True)))
    op.execute("INSERT INTO companies (company_name) VALUES ('Arkah')")
    op.execute("INSERT INTO roles (role_name) VALUES ('super-admin')")
    op.execute("INSERT INTO permissions (display_name, code) VALUES "
        "('Manage users', 'users.manage'), ('View users', 'users.view'), "
        "('View roles', 'roles.view'), ('View permissions', 'permissions.view'), "
        "('View login history', 'logins.view')")


def downgrade():
    op.drop_table("login_limits")
    op.drop_table("login_events")
    op.drop_table("user_permissions")
    op.drop_table("users")
    op.drop_table("role_superiors")
    op.drop_table("permissions")
    op.drop_table("roles")
    op.drop_table("companies")
