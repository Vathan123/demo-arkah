"""Add the roles.manage permission."""
from alembic import op

revision = "004_adding_roles_manage"
down_revision = "003_convert_ids_to_uuid"
branch_labels = None
depends_on = None


def upgrade():
    op.execute("INSERT INTO permissions (display_name, code) VALUES ('Manage roles', 'roles.manage')")


def downgrade():
    # The foreign key prevents deleting this permission while it is assigned.
    op.execute("DELETE FROM permissions WHERE code = 'roles.manage'")
