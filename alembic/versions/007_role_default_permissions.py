"""Store the default permission selections for roles."""
from alembic import op
import sqlalchemy as sa

revision = "007_role_default_permissions"
down_revision = "006_refresh_sessions"
branch_labels = None
depends_on = None


def upgrade() -> None:
    op.create_table(
        "role_default_permissions",
        sa.Column("role_id", sa.Uuid(), sa.ForeignKey("roles.id", ondelete="CASCADE"),
                  primary_key=True),
        sa.Column("permission_id", sa.Uuid(),
                  sa.ForeignKey("permissions.id", ondelete="CASCADE"), primary_key=True),
    )


def downgrade() -> None:
    op.drop_table("role_default_permissions")
