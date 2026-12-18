# Arakh backend

FastAPI foundation using PostgreSQL, SQLAlchemy and manually authored Alembic migrations. Includes the first access-control module: companies, roles, users, permissions and login audit.

## Local development

Requires Python 3.12 or 3.13 and PostgreSQL. From `backend/` in PowerShell:

```powershell
python -m venv .venv
.venv\Scripts\Activate.ps1
pip install -e ".[dev]"
Copy-Item .env.example .env
# Update DATABASE_URL in .env for your PostgreSQL instance.
uvicorn app.main:app --reload
```

Open http://localhost:8000/docs for OpenAPI and http://localhost:8000/api/v1/health for application liveness. The health endpoint does not check database connectivity. Configuration is loaded from environment variables or `.env`; environment variables take precedence. Do not commit `.env`.

Alternatively, run `docker compose up --build` for the API and a local PostgreSQL container. PostgreSQL is exposed on host port 55432 by default (set `POSTGRES_HOST_PORT` to change it). The sample credentials are only for local development. Stop with `docker compose down`; data persists in a Docker volume.

## Database and migrations

Models inherit `app.db.base.Base`; import future model modules in `alembic/env.py` for metadata registration. Request handlers can depend on `app.api.dependencies.DbSession`; services own transaction boundaries, and must commit successful writes explicitly. Uncommitted work is rolled back when a session closes or an error occurs.

The initial revision `001_adding_initial_tables.py` creates the access-control tables and seeds the Arkah company and super-admin role. Create every future revision by hand under `alembic/versions` with a numbered matching revision identifier and a `down_revision` pointing to its predecessor. Write `upgrade()` and `downgrade()` explicitly; see the root `BACKEND_RULES.md`. Never use autogenerate. After a revision is reviewed, apply it separately:

```powershell
alembic upgrade head
alembic current
```

Application startup does not apply migrations or create tables. Review and test downgrades only against disposable databases unless explicitly planned.

## Shared contracts and checks

Use `ApiResponse` for success, the registered exception handlers for errors, and `Pagination` with `pagination_meta` and `ListResponse` for list endpoints. See the root `BACKEND_RULES.md` for exact shapes and constraints. Run:

```powershell
pytest
ruff check .
```

## Docker and Make

From `backend/`, run `make up` to build and start the API and PostgreSQL. Use `make logs`, `make test`, `make lint`, `make migrate`, and `make down` for common tasks. `make down` keeps the PostgreSQL volume. Migrations are always applied explicitly and are never created or applied automatically.

GNU Make is not included with Windows by default. If it is unavailable, use the corresponding Docker Compose commands directly:

```powershell
docker compose up --build -d api
docker compose logs -f api db
docker compose run --build --rm test
docker compose run --build --rm test ruff check app tests
docker compose run --rm api alembic upgrade head
docker compose down
```


## Access module

The initial migration seeds the company `Arkah`, the `super-admin` role and initial permission codes. It does not create a password or a login account. Apply migrations explicitly with `make migrate` or `docker compose run --rm api alembic upgrade head`. Never use the migration downgrade command on a database containing data you need.

Before running the API, set a random `JWT_SECRET` of at least 32 bytes in the backend `.env` file or the environment. For HTTPS deployments use `COOKIE_SECURE=true`. For local HTTP development only, set `COOKIE_SECURE=false`. Set `ALLOWED_ORIGINS` to a JSON list of trusted frontend origins (for example `["http://localhost:3000"]`). Choose `COOKIE_SAMESITE` and allowed origins for your deployment; cross-site cookies require HTTPS and may be blocked by browsers. Do not commit secrets.

After applying the migration, create the first administrator through an explicit one-time command. In PowerShell, set `BOOTSTRAP_USER_ID`, `BOOTSTRAP_NAME` and `BOOTSTRAP_PASSWORD` as environment variables, then run `docker compose run --rm -e BOOTSTRAP_USER_ID -e BOOTSTRAP_NAME -e BOOTSTRAP_PASSWORD api python scripts/bootstrap_admin.py`. The command refuses to run after a super-admin account exists. Remove these variables from your shell when finished. For a local Python environment, run `python scripts/bootstrap_admin.py` with the same variables and the correct `DATABASE_URL`.

Sign in with `POST /api/v1/auth/login` using `company_id`, `user_id`, and `password`. The response contains user information, effective permissions and a CSRF token; the JWT is stored in an HttpOnly cookie. Send that cookie and the `X-CSRF-Token` header from the login response for authenticated POST/PATCH requests. GET requests use the cookie. The client must allow credentials for cross-origin calls. Password change requires the current password and invalidates existing tokens, so the user must sign in again.

Login is rate-limited using shared PostgreSQL state. Defaults are five failed attempts per company/user per 15 minutes with a 15-minute block and 100 requests per IP per 15 minutes. Settings are `LOGIN_ACCOUNT_FAILURES`, `LOGIN_WINDOW_MINUTES` and `LOGIN_IP_REQUESTS` and may be set in the backend `.env` file for Docker Compose or local Python. A 429 response includes `Retry-After`. The server uses the directly connected IP; configure the deployment's proxy layer carefully if a reverse proxy is used. Expired limiter entries are reset when accessed; operational cleanup/retention still needs to be configured for high traffic.

All successful logins are recorded; `/api/v1/logins` returns individual events and each event's total count for its UTC day, and `/api/v1/logins/first` returns the earliest recorded successful login per user. Both require access permissions. Failed logins affect rate-limit counters but are not individually recorded as audit events.

Integration tests require a **disposable** PostgreSQL database with the migration already applied. Set `TEST_DATABASE_URL` to its connection URL, then run `pytest`. Without that variable, database integration tests are skipped. They create records in the supplied database.


## Profile image when creating a user

The existing JSON `POST /api/v1/users` remains supported. For file uploads, send `multipart/form-data` to `POST /api/v1/users/with-profile` with `user_id`, `name`, `password` and `role_id`; optionally add `phone_number`, `status`, repeated `permission_ids` fields and one `image` file. Supply the login cookie and `X-CSRF-Token`; the caller needs `users.manage`. The company is taken from the authenticated userâ€™s current database record; do not send `company_id`. The image is optional. The response includes `data.profile_url`, or null when no image was provided.

Create a **public** Supabase Storage bucket first and configure `SUPABASE_URL` (HTTPS project URL), `SUPABASE_BUCKET` and `SUPABASE_SECRET_KEY` in `.env` or the server environment. This uses a backend-only secret key; do not expose it to the browser or commit it. Supabase secret keys bypass storage policies. Files in the public bucket can be read by anyone with their URL. Private buckets require a different signed-URL design.

Images must be actual JPEG, PNG or WebP files no larger than 5 MB. Files get random storage names. On a normal database failure after upload, the backend attempts to remove the uploaded object; a network interruption or failed cleanup may leave an orphaned object that needs operational cleanup. The database and Supabase are separate systems, so the operation is not a single atomic transaction. The integration tests mock Supabase; real credentials and bucket access must be verified in your environment.

See `DATABASE_SCHEMA.md` for database nullability and required API fields.

All company, role, permission and user `status` fields use `"active"` or `"inactive"` (default `"active"`). Apply migration `002_status_active_inactive` before running this version. Boolean status values are no longer accepted by the API. `is_visible` remains a boolean.


## API route files

`app/api/router.py` registers the versioned routes. In `app/api/v1/`, each file groups related endpoints: `auth.py` handles login and password changes; `users.py` handles users, profile uploads, companies and permissions; `roles.py` handles roles; `logins.py` provides login history; and `health.py` provides the health check. `list_helpers.py` contains the shared list response helper.

The access token includes the internal UUID `id` (the `users.id` primary key) and the role name at login, in addition to `sub`, `ver`, CSRF, issue time and expiry. These claims are signed, not encrypted, and the role may become stale. Authorization always uses the current user, role and permissions from the database; tokens with old numeric IDs are invalid after the UUID migration and users must sign in again.


## UUID migration

Migration `003_convert_ids_to_uuid` replaces numeric record IDs with database-generated UUIDs and updates existing foreign keys. Back up the database and coordinate deployment with clients before applying it: all externally stored numeric IDs and existing login tokens will stop working. The migration requires PostgreSQL 13 or later, takes table locks and **cannot be downgraded**; restoring the pre-migration backup is the rollback path. It does not change the human-entered `users.user_id` login field, the hashed `login_limits.key`, or Alembic's internal revision identifier. Previously stored profile URLs remain unchanged.

Authenticated user creation uses the current sessionâ€™s company, including for super-admins. The `user_id` supplied in the request is the new userâ€™s login ID; the acting user is resolved from the session. Login remains an exception and requires `company_id` to identify the account before a session exists. Creating a company creates a new resource and therefore does not take an existing company ID.

Creating and updating shared roles requires the `roles.manage` permission; super-admins have access automatically. The super-admin role itself remains protected from modification. Run migration `004_adding_roles_manage` to add this permission before assigning it.

API request and response documentation is available in [docs/contracts](docs/contracts/README.md).


## Daily session expiration

Every access token is capped at the next 05:00 Asia/Kolkata cutoff (or the normal `TOKEN_EXPIRE_MINUTES` expiry, whichever is earlier). The current default is still 60 minutes. On every authenticated request, tokens issued before the most recent 05:00 cutoff are rejected, including tokens issued by an older application version. Users who sign in after the cutoff remain signed in until their normal expiry or the next cutoff.

Set a dedicated, randomly generated `SYSTEM_TOKEN` of at least 32 UTF-8 bytes in the backend environment or Docker Compose `.env`. Keep it separate from `JWT_SECRET` and do not expose it to browser clients. Configure your external scheduler to call `POST /api/v1/system/expire-access-tokens` daily at `0 5 * * *` in `Asia/Kolkata`, with header `Authorization: Bearer <SYSTEM_TOKEN>`. The endpoint reports the most recent enforced cutoff; it is safe to retry and does not invalidate users who signed in after 05:00. It has no request body and uses the shared response envelope. With a missing/short configured token it returns 503; a missing or incorrect bearer token returns 401. The cutoff is enforced automatically even if the scheduler does not call the endpoint. Configure the scheduler separately; this project does not start it.
