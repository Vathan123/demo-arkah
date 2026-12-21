"""Backfill company memberships and keep built-in role defaults current."""
import sqlalchemy as sa
from alembic import op

revision = "008_multi_company_access"
down_revision = "007_role_default_permissions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "user_company_memberships",
        sa.Column("id", sa.Uuid(), server_default=sa.text("gen_random_uuid()"), primary_key=True),
        sa.Column("user_id", sa.Uuid(), sa.ForeignKey("users.id", ondelete="CASCADE"), nullable=False),
        sa.Column("company_id", sa.Uuid(), sa.ForeignKey("companies.id"), nullable=False),
        sa.Column("status", sa.String(8), server_default="active", nullable=False),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), nullable=False),
        sa.UniqueConstraint("user_id", "company_id", name="uq_user_company_memberships_user_company"),
        sa.CheckConstraint("status IN ('active', 'inactive')", name="ck_user_company_membership_status"),
    )
    op.create_index("ix_user_company_memberships_company_status", "user_company_memberships",
                    ["company_id", "status"])
    op.execute("""
        INSERT INTO user_company_memberships (user_id, company_id)
        SELECT id, company_id FROM users
    """)
    op.alter_column("login_events", "company_id", existing_type=sa.Uuid(), nullable=True)
    # Hold off permission writes until both the trigger and backfill are committed.
    op.execute("LOCK TABLE permissions IN SHARE ROW EXCLUSIVE MODE")
    op.execute("""
        CREATE FUNCTION sync_super_admin_role_default() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            IF NEW.status = 'active' THEN
                INSERT INTO role_default_permissions (role_id, permission_id)
                SELECT id, NEW.id FROM roles WHERE role_name = 'super-admin'
                ON CONFLICT (role_id, permission_id) DO NOTHING;
            ELSE
                DELETE FROM role_default_permissions AS defaults USING roles
                WHERE defaults.role_id = roles.id AND roles.role_name = 'super-admin'
                  AND defaults.permission_id = NEW.id;
            END IF;
            RETURN NEW;
        END;
        $$
    """)
    op.execute("""
        CREATE TRIGGER sync_super_admin_role_default
        AFTER INSERT OR UPDATE OF status ON permissions
        FOR EACH ROW EXECUTE FUNCTION sync_super_admin_role_default()
    """)
    op.execute("""
        DELETE FROM role_default_permissions AS defaults USING roles, permissions
        WHERE defaults.role_id = roles.id AND roles.role_name = 'super-admin'
          AND defaults.permission_id = permissions.id AND permissions.status <> 'active'
    """)
    op.execute("""
        INSERT INTO role_default_permissions (role_id, permission_id)
        SELECT roles.id, permissions.id FROM roles CROSS JOIN permissions
        WHERE roles.role_name = 'super-admin' AND permissions.status = 'active'
        ON CONFLICT (role_id, permission_id) DO NOTHING
    """)


def downgrade() -> None:
    op.execute("LOCK TABLE user_company_memberships IN ACCESS EXCLUSIVE MODE")
    op.execute("LOCK TABLE login_events IN ACCESS EXCLUSIVE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM user_company_memberships m JOIN users u ON u.id = m.user_id
                WHERE m.company_id <> u.company_id OR m.status <> 'active'
            ) OR EXISTS (
                SELECT 1 FROM users u WHERE NOT EXISTS (
                    SELECT 1 FROM user_company_memberships m
                    WHERE m.user_id = u.id AND m.company_id = u.company_id
                )
            ) OR EXISTS (SELECT 1 FROM login_events WHERE company_id IS NULL) THEN
                RAISE EXCEPTION 'Downgrade would lose membership changes or global login events';
            END IF;
        END;
        $$
    """)
    op.execute("DROP TRIGGER sync_super_admin_role_default ON permissions")
    op.execute("DROP FUNCTION sync_super_admin_role_default()")
    op.alter_column("login_events", "company_id", existing_type=sa.Uuid(), nullable=False)
    op.drop_table("user_company_memberships")
