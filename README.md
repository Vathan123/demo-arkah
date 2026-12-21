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

Open http://localhost:8000/docs for OpenAPI and http://localhost:8000/api/v1/health for application liveness. If port 8000 is occupied, set `API_HOST_PORT` in `.env` and use that port in the URLs and the frontend `BACKEND_URL`. The health endpoint does not check database connectivity or migrations; verify the intended database with `alembic current` before diagnosing login errors. Configuration is loaded from environment variables or `.env`; environment variables take precedence. Do not commit `.env`.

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

Sign in with `POST /api/v1/auth/login` using `user_id` and `password`. The response contains user information and permission codes; it sets HttpOnly `lt_access` and `lt_refresh` cookies and a readable `lt_csrf` cookie. Copy `lt_csrf` into the `X-CSRF-Token` header for authenticated POST/PATCH requests. Call `POST /api/v1/auth/refresh` with the refresh cookie and CSRF header to rotate all three cookies. The refresh session ends at the 05:00 Asia/Kolkata cutoff. GET requests use the cookie. The client must allow credentials for cross-origin calls. Password change requires the current password and invalidates existing tokens, so the user must sign in again.

Login is rate-limited using shared PostgreSQL state. Defaults are five failed attempts per user per 15 minutes with a 15-minute block and 100 requests per IP per 15 minutes. Settings are `LOGIN_ACCOUNT_FAILURES`, `LOGIN_WINDOW_MINUTES` and `LOGIN_IP_REQUESTS` and may be set in the backend `.env` file for Docker Compose or local Python. A 429 response includes `Retry-After`. The server uses the directly connected IP; configure the deployment's proxy layer carefully if a reverse proxy is used. Expired limiter entries are reset when accessed; operational cleanup/retention still needs to be configured for high traffic.

All successful logins are recorded; `/api/v1/logins` returns individual events and each event's total count for its UTC day, and `/api/v1/logins/first` returns the earliest recorded successful login per user. Both require access permissions. Failed logins affect rate-limit counters but are not individually recorded as audit events.

Integration tests require a **disposable** PostgreSQL database with the migration already applied. Set `TEST_DATABASE_URL` to its connection URL, then run `pytest`. Without that variable, database integration tests are skipped. They create records in the supplied database. Masters checks live in `tests/test_masters_integration.py`; stock checks live in `tests/test_stock_integration.py`. Both require the latest Alembic revision.


## Profile image when creating a user

The existing JSON `POST /api/v1/users` remains supported. For file uploads, send `multipart/form-data` to `POST /api/v1/users/with-profile` with `user_id`, `name`, `password` and `role_id`; optionally add `phone_number`, `status`, repeated `permission_ids` fields and one `image` file. Supply the login cookie and `X-CSRF-Token`; the caller needs `users.manage`. Send the selected company UUID as `?company_id=<company_uuid>`. Super-admins can also supply the initial memberships with repeated `company_ids` form fields. Include the selected company in that list. The image is optional. The response includes `data.profile_url`, or null when no image was provided.

Create a **public** Supabase Storage bucket first and configure `SUPABASE_URL` (HTTPS project URL), `SUPABASE_BUCKET` and `SUPABASE_SECRET_KEY` in `.env` or the server environment. This uses a backend-only secret key; do not expose it to the browser or commit it. Supabase secret keys bypass storage policies. Files in the public bucket can be read by anyone with their URL. Private buckets require a different signed-URL design.

Images must be actual JPEG, PNG or WebP files no larger than 5 MB. Files get random storage names. On a normal database failure after upload, the backend attempts to remove the uploaded object; a network interruption or failed cleanup may leave an orphaned object that needs operational cleanup. The database and Supabase are separate systems, so the operation is not a single atomic transaction. The integration tests mock Supabase; real credentials and bucket access must be verified in your environment.

See `DATABASE_SCHEMA.md` for database nullability and required API fields.


## Stock module

Migration `013_stock_inventory_module` adds GRNs, GRN item lines, inventory balances, stock movements, stock adjustments, transfers and their item lines, plus the financial-year numbering counters. It seeds `stock.view` and `stock.manage`; super-admin access is handled by the existing permission mechanism. The migration must be applied explicitly with `make migrate` or the Alembic command above.

Draft GRNs and transfers do not change inventory. Submitting either validates the full record and updates inventory plus the movement ledger in one database transaction. Submitted GRNs cannot be cancelled; a draft can be cancelled with a reason. Transfers can only be edited while draft. Adjustments use signed quantity changes. Any operation that would make stock negative is rejected. Services and non-stock items are not accepted for stock operations.

Adjustment and transfer numbers use `ADJ-YY-YY-NNN` and `TRS-YY-YY-NNN`, separately per company and Indian financial year (April through March). GRN creation requires a client idempotency key. See [the stock API contract](docs/contracts/stock.md) for requests, responses, permissions and filters.

All company, role, permission and user `status` fields use `"active"` or `"inactive"` (default `"active"`). Apply migration `002_status_active_inactive` before running this version. Boolean status values are no longer accepted by the API. `is_visible` remains a boolean.


## API route files

`app/api/router.py` registers the versioned routes. In `app/api/v1/`, each file groups related endpoints: `auth.py` handles login and password changes; `users.py` handles users, profile uploads, companies and permissions; `roles.py` handles roles; `logins.py` provides login history; and `health.py` provides the health check. `list_helpers.py` contains the shared list response helper.

The access token includes the internal UUID `id` (the `users.id` primary key) and the role name at login, in addition to `sub`, `ver`, CSRF, issue time and expiry. These claims are signed, not encrypted, and the role may become stale. Authorization always uses the current user, role and permissions from the database; tokens with old numeric IDs are invalid after the UUID migration and users must sign in again.


## UUID migration

Migration `003_convert_ids_to_uuid` replaces numeric record IDs with database-generated UUIDs and updates existing foreign keys. Back up the database and coordinate deployment with clients before applying it: all externally stored numeric IDs and existing login tokens will stop working. The migration requires PostgreSQL 13 or later, takes table locks and **cannot be downgraded**; restoring the pre-migration backup is the rollback path. It does not change the human-entered `users.user_id` login field, the hashed `login_limits.key`, or Alembic's internal revision identifier. Previously stored profile URLs remain unchanged.

Authenticated user creation uses the current sessionâ€™s company, including for super-admins. The `user_id` supplied in the request is the new userâ€™s login ID; the acting user is resolved from the session. Login uses the globally unique `user_id` and does not require `company_id`. Creating a company creates a new resource and therefore does not take an existing company ID.

Creating and updating roles requires `roles.manage` and access to the owning company; super-admins have access automatically. The super-admin role itself remains protected from modification. Run migration `004_adding_roles_manage` to add this permission before assigning it.

API request and response documentation is available in [docs/contracts](docs/contracts/README.md).


## Masters module

Migration `011_masters_module` creates the company-owned `customers`, `items`, `suppliers` and `facilities` tables, the per-company `customer_code_sequences` counter, and the `masters.view` and `masters.manage` permissions. The built-in `super-admin` role receives both permissions through the database trigger from migration 008. Downgrading removes Masters data and any user grants or role defaults for these permissions; test downgrades only on disposable databases.

All Masters endpoints live under `/api/v1/masters`. Create and list requests require `?company_id=<company_uuid>`, and writes need the login cookie plus `X-CSRF-Token`. `masters.view` permits list and detail endpoints; `masters.manage` permits creates, patches, conversions and item image uploads. See [the Masters contract](docs/contracts/masters.md) for fields and rules. Customer codes are generated as a per-company `CUST-001` sequence and are not caller-editable. Item codes are caller-supplied and unique within a company case-insensitively. Item images can be sent as an HTTPS `image_url` or uploaded through the multipart endpoints using the existing Supabase Storage integration.


## Daily session expiration

Every access token is capped at the next 05:00 Asia/Kolkata cutoff (or the normal `TOKEN_EXPIRE_MINUTES` expiry, whichever is earlier). The current default is still 60 minutes. On every authenticated request, tokens issued before the most recent 05:00 cutoff are rejected, including tokens issued by an older application version. Users who sign in after the cutoff remain signed in until their normal expiry or the next cutoff.

Set a dedicated, randomly generated `SYSTEM_TOKEN` of at least 32 UTF-8 bytes in the backend environment or Docker Compose `.env`. Keep it separate from `JWT_SECRET` and do not expose it to browser clients. Configure your external scheduler to call `POST /api/v1/system/expire-access-tokens` daily at `0 5 * * *` in `Asia/Kolkata`, with header `Authorization: Bearer <SYSTEM_TOKEN>`. The endpoint reports the most recent enforced cutoff; it is safe to retry and does not invalidate users who signed in after 05:00. It has no request body and uses the shared response envelope. With a missing/short configured token it returns 503; a missing or incorrect bearer token returns 401. The cutoff is enforced automatically even if the scheduler does not call the endpoint. Configure the scheduler separately; this project does not start it.

Migration `005_global_user_id` enforces globally unique login IDs. It fails if any existing `user_id` is duplicated across companies; resolve duplicates before applying. The change resets account-specific rate-limit tracking because the limiter now uses the globally unique ID.


## ngrok and CORS

By default, HTTPS origins on ngrok-managed subdomains are allowed for credentialed CORS and login: `ngrok-free.app`, `ngrok-free.dev`, `ngrok-free.pizza`, `ngrok.app`, `ngrok.dev`, `ngrok.pizza` and `ngrok.io`. The `ngrok-skip-browser-warning` request header is allowed in browser preflights. Anyone can control an ngrok subdomain, so this broad policy is intended for development only. For production, set `ALLOW_NGROK_ORIGINS=false` and configure `ALLOWED_ORIGINS` to only your trusted frontend origin(s).

For a frontend and API on different sites, HTTPS plus `COOKIE_SECURE=true` and `COOKIE_SAMESITE=none` are needed for cross-site cookies. The frontend must send credentials (for example, `fetch(..., { credentials: "include" })`) and the CSRF header on protected writes. Browser third-party-cookie restrictions may still block cookies even with these settings. Restart the API after changing environment variables.

`lt_csrf` is host-only, so frontend JavaScript on a different host cannot read the API host cookie. Use a same-origin reverse proxy for the frontend and API, or another explicitly designed trusted-origin solution; simply setting CORS or SameSite does not make the cookie readable across domains.

Migration `006_refresh_sessions` must be applied before deploying the three-cookie login. Existing `access_token` sessions do not use the new cookie names, so users must log in again after deployment. Expired refresh session rows are not automatically cleaned up yet.

Use `POST /api/v1/auth/logout` with the refresh and CSRF cookies and the matching `X-CSRF-Token` header to revoke the current session and clear all three cookies. Other sessions remain active. Access tokens issued before session-bound logout was introduced must be refreshed or replaced by a fresh login.


## Multi-company deployment

Migration `009_company_owned_roles` scopes ordinary roles to companies and preserves the global super-admin role. Send `?company_id=<company_uuid>` on role creation and listing. Role detail, default permissions and PATCH requests use the role UUID.

Migration `008_multi_company_access` backfills existing users' memberships and super-admin role defaults. Stop the old API during the migration so new users cannot be created without memberships. With the updated image built, run `docker compose run --rm --no-deps api alembic upgrade head` before starting the API again. Migration `010_drop_user_company_id` removes the legacy company column after checking the membership backfill. Back up the database before this migration. Restoring the original per-user selections requires a pre-010 backup.

On login, use `data.user.companies` to build the company selector. The single-company response fields identify the first accessible company by name and UUID, or null. Send the selected UUID on scoped creates and lists. Use `PUT /api/v1/users/{user_id}/memberships?company_id=<company_uuid>` as a super-admin to grant or revoke a user's access by setting the membership status. See the [access contracts](docs/contracts/access.md) for request and response details.
## Enquiries, quotations and background extraction

Quotation items may contain optional `splits` with a `split_key` and positive `qty`.
When present, split quantities must equal the item quantity. Quote POST accepts
them; draft PATCH replaces an item's splits when supplied and leaves them as-is
when omitted. Quote item responses always include a `splits` array. Migration
`015_quotation_splits` creates the table and must be applied explicitly.

The sales module adds references, enquiries with nested items, direct quotations,
and document extraction. See [the API contract](docs/contracts/enquiries.md) for
sample requests/responses for every endpoint.

Creating an enquiry or direct quotation creates its reference automatically in
the same database transaction. Drafts can have no items. PATCH identifies an
existing line with its line UUID `id`; a row without that ID adds a line. Omitted
rows stay unchanged. Enquiry GET by ID includes items with names and pagination.

Upload requirement files to `POST /api/v1/enquiries/{id}/extractions` using multipart
`files`. The API stores each file in Supabase and commits one pending extraction
per file, returning HTTP 202. A separate worker reads the database queue and calls
Gemini. It processes files in order per enquiry and appends extracted item rows.
It never copies extracted quantity into final quantity: users must enter the final
quantity before enquiry submission. An earlier failed file holds later files until
retried. Three failed attempts mark the extraction failed; the retry endpoint grants
another three and preserves lifetime attempt counts. A worker lease is a temporary
claim that expires after a crash; its token prevents an old worker from saving over
a newer attempt. Item inserts and job completion commit together.

Enquiry submission requires matched active lines with positive final quantities
and no pending/processing extraction. It generates a draft quotation on the same
reference with zero prices. Submitted documents cannot be edited or cancelled.
Quotation PATCH updates prices and a total `discount_amount`. The discount reduces
the taxable amount before GST and is distributed proportionally over lines. GST
comes from numeric text in the item master and is rounded per line to two decimals.
Quotation submission requires a promoted customer and main items.

To run the new module with Docker, set the existing Supabase settings plus
`GEMINI_API_KEY` and `GEMINI_MODEL` in `.env` (see `.env.example`). Do not replace an
existing `.env`. Then explicitly build, migrate, and start:

```sh
make build
make migrate
make up
make logs
```

Without Make, use `docker compose build api`, `docker compose run --rm api alembic
upgrade head`, then `docker compose up --build -d api extraction-worker`.
Migrations never run automatically on startup. For local Python, run
`python -m app.workers.extraction_worker` separately from Uvicorn; `--once` checks
for and processes at most one queued job. Missing Gemini configuration causes
extraction attempts to fail safely; configure it before starting the worker.

Accepted formats are JPEG/PNG/WebP, PDF, .xlsx/.xls, UTF-8 text and CSV, at most
15 MiB per file. Files are retained in the existing public Supabase bucket.
Storage and Gemini tests simulate provider calls; a live upload requires real
credentials and a supported model. API transport follows Google's documented
[generateContent](https://ai.google.dev/api/generate-content) and
[document processing](https://ai.google.dev/gemini-api/docs/document-processing)
interfaces. Revisions and Word uploads are outside this release.



### Sales code organization

Routes have separate module folders: `app/api/v1/enquiries/router.py`,
`quotations/router.py`, `references/router.py`, and `extractions/router.py`.
Each folder exports its own router through `__init__.py`; `app/api/router.py`
registers them and gives each module its own group in `/docs`.

Matching services are `enquiry_service.py`, `quotation_service.py`,
`reference_service.py`, and `extraction_service.py` in `app/services/`.
The enquiry service manages drafts and submission; the quotation service manages
prices, discounts, GST and generated quotations; the reference service creates
and presents references; the extraction service handles uploads and retries.
Shared visibility checks live in `sales_access.py` and reusable line/pagination
helpers in `sales_common.py`. Submitting an enquiry calls the quotation service,
then saves the enquiry and quotation together in one transaction.

The former combined `documents.py` router and `sales_service.py` have been
replaced by these module files. Endpoint URLs and response contracts are preserved.
