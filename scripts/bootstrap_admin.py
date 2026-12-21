"""Create the initial Arkah administrator once, using environment variables."""
import os

from sqlalchemy import select, text

from app.core.security import hash_password
from app.db.session import create_session
from app.models.access import Role, User
from app.models.company import Company
from app.services.access_service import update_membership


def main():
    user_id = os.environ.get("BOOTSTRAP_USER_ID", "").strip()
    name = os.environ.get("BOOTSTRAP_NAME", "").strip()
    password = os.environ.get("BOOTSTRAP_PASSWORD", "")
    if not user_id or not name or not password:
        raise SystemExit("Set BOOTSTRAP_USER_ID, BOOTSTRAP_NAME and BOOTSTRAP_PASSWORD")
    with create_session() as session:
        with session.begin():
            session.execute(text("SELECT pg_advisory_xact_lock(549291021)"))
            role = session.scalar(select(Role).where(Role.role_name == "super-admin"))
            company = session.scalar(select(Company).where(Company.company_name == "Arkah"))
            if role is None or company is None:
                raise SystemExit("Run the initial Alembic migration first")
            if session.scalar(select(User.id).where(User.role_id == role.id).limit(1)) is not None:
                raise SystemExit("A super-admin user already exists; bootstrap is disabled")
            user = User(user_id=user_id, name=name,
                        password_hash=hash_password(password), role_id=role.id,
                        status="active", token_version=0)
            session.add(user)
            session.flush()
            update_membership(session, user.id, company.id, "active")
    print("Initial super-admin created")


if __name__ == "__main__":
    main()
