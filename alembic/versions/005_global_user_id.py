"""Require globally unique login user IDs."""
from alembic import op

revision = "005_global_user_id"
down_revision = "004_adding_roles_manage"
branch_labels = None
depends_on = None


def upgrade():
    # Lock writes while checking duplicates and changing the uniqueness constraint.
    op.execute("LOCK TABLE users IN ACCESS EXCLUSIVE MODE")
    op.execute("""DO $$ BEGIN
        IF EXISTS (SELECT 1 FROM users GROUP BY user_id HAVING COUNT(*) > 1) THEN
            RAISE EXCEPTION 'Duplicate login user_id values exist across companies; resolve them before applying migration 005';
        END IF;
    END $$""")
    op.create_unique_constraint("users_user_id_key", "users", ["user_id"])
    op.drop_constraint("users_company_id_user_id_key", "users", type_="unique")


def downgrade():
    op.create_unique_constraint("users_company_id_user_id_key", "users", ["company_id", "user_id"])
    op.drop_constraint("users_user_id_key", "users", type_="unique")
