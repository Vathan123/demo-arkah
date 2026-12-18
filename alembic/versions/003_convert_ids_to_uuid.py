"""Convert existing numeric IDs and foreign keys to UUIDs.

Irreversible: legacy numeric IDs are discarded. Back up before applying.
"""
from alembic import op

revision = "003_convert_ids_to_uuid"
down_revision = "002_status_active_inactive"
branch_labels = None
depends_on = None

TABLES = ("companies", "roles", "permissions", "users", "login_events")
LINKS = (("users", "company_id", "companies"), ("users", "role_id", "roles"),
         ("role_superiors", "role_id", "roles"), ("role_superiors", "superior_role_id", "roles"),
         ("user_permissions", "user_id", "users"), ("user_permissions", "permission_id", "permissions"),
         ("login_events", "user_id", "users"), ("login_events", "company_id", "companies"))


def upgrade():
    # PostgreSQL 13+ provides gen_random_uuid(). Temporary columns preserve all references.
    for table in TABLES:
        op.execute(f'ALTER TABLE {table} ADD COLUMN uuid_new uuid DEFAULT gen_random_uuid() NOT NULL')
    for table, column, target in LINKS:
        op.execute(f'ALTER TABLE {table} ADD COLUMN {column}_uuid uuid')
        op.execute(f'UPDATE {table} t SET {column}_uuid = r.uuid_new FROM {target} r WHERE t.{column} = r.id')
        op.execute(f'ALTER TABLE {table} ALTER COLUMN {column}_uuid SET NOT NULL')
    for table, name in (("users", "users_company_id_fkey"), ("users", "users_role_id_fkey"),
        ("role_superiors", "role_superiors_role_id_fkey"), ("role_superiors", "role_superiors_superior_role_id_fkey"),
        ("user_permissions", "user_permissions_user_id_fkey"), ("user_permissions", "user_permissions_permission_id_fkey"),
        ("login_events", "login_events_user_id_fkey"), ("login_events", "login_events_company_id_fkey")):
        op.drop_constraint(name, table, type_="foreignkey")
    op.drop_constraint("users_company_id_user_id_key", "users", type_="unique")
    for table in ("role_superiors", "user_permissions", *reversed(TABLES)):
        op.drop_constraint(f"{table}_pkey", table, type_="primary")
    for table, column, target in LINKS:
        op.drop_column(table, column)
        op.alter_column(table, f"{column}_uuid", new_column_name=column)
    for table in TABLES:
        op.drop_column(table, "id")
        op.alter_column(table, "uuid_new", new_column_name="id")
        op.create_primary_key(f"{table}_pkey", table, ["id"])
    op.create_primary_key("role_superiors_pkey", "role_superiors", ["role_id", "superior_role_id"])
    op.create_primary_key("user_permissions_pkey", "user_permissions", ["user_id", "permission_id"])
    op.create_unique_constraint("users_company_id_user_id_key", "users", ["company_id", "user_id"])
    for table, column, target in LINKS:
        op.create_foreign_key(f"{table}_{column}_fkey", table, target, [column], ["id"])
    op.create_index("ix_users_company_id", "users", ["company_id"])
    op.create_index("ix_login_events_user_id", "login_events", ["user_id"])
    op.create_index("ix_login_events_company_id", "login_events", ["company_id"])


def downgrade():
    raise RuntimeError("UUID migration cannot be downgraded without restoring a pre-migration backup")
