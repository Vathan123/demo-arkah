"""Assign ordinary roles to companies while retaining the built-in global role."""
import sqlalchemy as sa
from alembic import op

revision = "009_company_owned_roles"
down_revision = "008_multi_company_access"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.add_column("roles", sa.Column("company_id", sa.Uuid(), nullable=True))
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM users u JOIN roles r ON r.id = u.role_id
                WHERE r.role_name <> 'super-admin'
                GROUP BY u.role_id HAVING count(DISTINCT u.company_id) > 1
            ) THEN
                RAISE EXCEPTION 'Assign ownership for roles shared by users of multiple original companies before migration';
            END IF;
        END $$
    """)
    op.execute("""
        UPDATE roles r SET company_id = COALESCE(
            (SELECT DISTINCT u.company_id FROM users u WHERE u.role_id = r.id),
            (SELECT c.id FROM companies c WHERE c.company_name = 'Arkah')
        ) WHERE r.role_name <> 'super-admin'
    """)
    op.execute("""
        DO $$
        BEGIN
            IF EXISTS (
                SELECT 1 FROM role_superiors rs JOIN roles r ON r.id = rs.role_id
                JOIN roles s ON s.id = rs.superior_role_id
                WHERE s.company_id IS NOT NULL AND s.company_id IS DISTINCT FROM r.company_id
            ) THEN
                RAISE EXCEPTION 'Resolve existing cross-company superior roles before migration';
            END IF;
        END $$
    """)
    op.create_foreign_key("roles_company_id_fkey", "roles", "companies", ["company_id"], ["id"])
    op.create_check_constraint(
        "ck_roles_company_scope", "roles",
        "(role_name = 'super-admin') = (company_id IS NULL)",
    )
    op.create_index("ix_roles_company_id", "roles", ["company_id"])


def downgrade() -> None:
    op.drop_index("ix_roles_company_id", table_name="roles")
    op.drop_constraint("ck_roles_company_scope", "roles", type_="check")
    op.drop_constraint("roles_company_id_fkey", "roles", type_="foreignkey")
    op.drop_column("roles", "company_id")
