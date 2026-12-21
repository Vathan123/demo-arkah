"""Remove the legacy user company after verifying the membership backfill."""
from alembic import op

revision = "010_drop_user_company_id"
down_revision = "009_company_owned_roles"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.execute("LOCK TABLE users IN ACCESS EXCLUSIVE MODE")
    op.execute("LOCK TABLE user_company_memberships IN SHARE MODE")
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM users u WHERE NOT EXISTS (
                    SELECT 1 FROM user_company_memberships m
                    WHERE m.user_id = u.id AND m.company_id = u.company_id
                )
            ) THEN
                RAISE EXCEPTION 'Cannot remove users.company_id until original company memberships are backfilled';
            END IF;
        END $$
    """)
    op.drop_index("ix_users_company_id", table_name="users")
    op.drop_constraint("users_company_id_fkey", "users", type_="foreignkey")
    op.drop_column("users", "company_id")


def downgrade() -> None:
    raise RuntimeError("Restore a pre-010 backup to recover the original user company selections")
