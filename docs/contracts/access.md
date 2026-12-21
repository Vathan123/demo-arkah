# Authentication and access API contracts

See [request and response examples](examples.md) for every endpoint. All paths are relative to `/api/v1`. Unless stated otherwise, requests are JSON and protected writes need both the access cookie and `X-CSRF-Token`. See [common conventions](common.md) for envelopes and pagination. The fields `id`, `company_id`, `role_id` and path IDs are UUID strings. The `company_ids` and `permission_ids` fields are arrays of UUID strings. The login `user_id` is a separate string.

## Health

### `GET /health`

Public. Returns HTTP 200 with `data: {"status": "ok"}`. It tests API liveness and does not check PostgreSQL.

## Authentication

### `POST /auth/login`

Public. Request:

```json
{"user_id": "operator1", "password": "example-password"}
```

Both fields are required; `user_id` is 1Ã¢â‚¬â€œ100 characters and password is 1Ã¢â‚¬â€œ256 characters. The user and role must be active. Company access is checked when a company-scoped endpoint is called. Success returns HTTP 200, sets HttpOnly `lt_access` and `lt_refresh` cookies plus a JavaScript-readable `lt_csrf` cookie, and returns `data` containing `user` and `permissions` (an array of effective active permission-code strings), with no token values in the JSON. For a super-admin, effective permissions contain all active permission codes. The login user object includes `companies`, an array of accessible active companies with `id` and `company_name`. The compatibility fields `company_id` and `company_name` identify the first accessible company ordered by name and UUID. Both are null if the array is empty. Use `data.user.companies` to populate the company selector. Read the permission codes from `data.permissions`. The login user object omits the permission field. Login failures are generic. Account and IP throttling can return 429; see [common conventions](common.md).

### `POST /auth/refresh`

Send `lt_refresh` and `lt_csrf` cookies and copy `lt_csrf` into the `X-CSRF-Token` header. No request body or access cookie is required. Success returns HTTP 200 with `data: null`, and rotates `lt_access`, `lt_refresh`, and `lt_csrf`. A missing/invalid/expired or previously used refresh token returns 401; a missing or incorrect CSRF value returns 403. The refresh session cannot extend beyond the 05:00 Asia/Kolkata cutoff. The previous refresh token becomes invalid immediately.

### `POST /auth/logout`

Send `lt_refresh` and `lt_csrf` cookies and copy `lt_csrf` into the `X-CSRF-Token` header. No request body or valid access cookie is required. Success returns HTTP 200 with `data: null`, revokes the current session, and clears `lt_access`, `lt_refresh`, and `lt_csrf`. Its access and refresh tokens cannot be reused; other sessions remain active. Missing, expired or revoked refresh sessions return 401; missing or invalid CSRF values return 403.

### `POST /auth/change-password`

Signed-in user only. Request: `{"current_password": "old-password", "new_password": "new-password"}`. Both are required; the new password must be at most 72 UTF-8 bytes and nonempty. It only changes the session user's password. Success returns 200 with `data: null`; existing access tokens are invalidated and the user must sign in again. Incorrect current password returns 400. No forgotten-password endpoint exists.

## Companies

### `GET /companies`

Returns companies ordered by company name then UUID. Super-admins can list all companies and both statuses. Other users see their active companies. Pass `status=active` or `status=inactive` to filter. Each entry has the same shape as the response to company creation.

### `POST /companies`

Super-admin only. Required: `company_name` (1Ã¢â‚¬â€œ200 characters). Optional: `phone_number` (up to 32), `address` (up to 500), `gstin` and `pan` (up to 32 each), and `status` (defaults to `active`). The optional text fields may be null. Success returns 201 with `data` containing `id` and all these fields.

## Roles

### `POST /roles?company_id=<company_uuid>`

Requires `roles.manage`. Request example:

```json
{"role_name": "Manager", "permission_ids": ["44444444-4444-4444-8444-444444444444"], "superior_role_ids": [], "status": "active"}
```

Supply the owning company UUID in the required query parameter. The backend checks company access before `roles.manage`. Keep `company_id` out of the JSON body. `permission_ids` must contain at least one distinct active permission UUID. Callers can select only permissions they already hold unless they are super-admins. The selections are defaults for setting up users. User access continues to come from explicit assignments. `role_name` is required (1Ã¢â‚¬â€œ100 characters) and globally unique. `superior_role_ids` is optional and defaults to `[]`. Use distinct UUIDs from the same company or the built-in super-admin UUID. `status` defaults to `active`. Returns 201 with a role object containing `id`, `company_id`, `role_name`, `status` and `superior_role_ids`.

### `GET /roles?company_id=<company_uuid>` and `GET /roles/{role_id}`

Require `roles.view`. The list requires the company query UUID and returns the company's roles plus the built-in super-admin role, whose `company_id` is null. Role detail uses the role UUID and checks access to its company. The paginated list adds `default_permissions` to each role. These use the same permission objects and ordering as the default-permissions endpoint. Roles with no defaults return an empty array. The super-admin entry includes all active permissions. The detail endpoint returns a single role object.

### `GET /roles/{role_id}/default-permissions`

Requires access to the role's company and `roles.view`. The built-in role is available across companies. Returns a paginated list ordered by code. For the built-in super-admin role, it returns every active permission, including permissions added by new modules and permissions hidden from the general permission picker. For other roles, it returns saved defaults with their current status. Migration 008 stores and maintains the built-in role defaults in PostgreSQL. Existing ordinary role defaults are preserved. A missing role returns 404.

### `PATCH /roles/{role_id}`

Requires `roles.manage`. Send any of `role_name`, `status`, `superior_role_ids`, and `permission_ids`. Supplied values cannot be null. Including `permission_ids` replaces the defaults and follows the same validation as creation. `superior_role_ids` replaces the existing list; send `[]` to remove all superior roles. IDs must exist and be unique, and the relationship must not create a cycle. Returns the updated role. The super-admin role and role ownership cannot be modified. Changing a role status requires super-admin when users assigned to it have active memberships in other active companies.

## Users

### `POST /users`

Requires `users.manage`. Example:

```json
{"user_id": "operator1", "name": "Operator", "password": "example-password", "role_id": "22222222-2222-4222-8222-222222222222", "permission_ids": [], "status": "active", "phone_number": null, "profile_url": null}
```

Required: `user_id` (1Ã¢â‚¬â€œ100 characters), `name` (1Ã¢â‚¬â€œ200), `password` (nonempty and at most 72 UTF-8 bytes), and active `role_id`. Optional: `company_ids` (initial membership UUIDs), `permission_ids` (array of distinct, active permission UUIDs, default `[]`), `status` (default `active`), `phone_number` (up to 32 characters or null), and `profile_url` (up to 2048 characters or null). Unknown fields are rejected. The `user_id` is globally unique across companies. Send the required `company_id` UUID in the query string. The backend checks access before checking `users.manage` and creates the user and all initial memberships in one transaction. If supplied, `company_ids` must include the query company and contain only distinct UUIDs of active companies. Omit it to create a membership in the selected company alone. Only a super-admin can add multiple memberships at creation. An ordinary role must belong to the selected company. Only a super-admin may assign the built-in role. Success returns 201 with a user object.

A user object has `id`, `company_id`, `companies`, `user_id`, `name`, `role` (the role object), `permissions` (assigned permission objects), `status`, `phone_number`, and `profile_url`. On company-scoped creates and lists, `company_id` is the selected company. By user UUID, it is the first visible company ordered by name and UUID, or null. It never includes the password hash. A permission object has `id`, `display_name`, `code`, `is_visible`, and `status`.

### `POST /users/with-profile`

Requires `users.manage`. Send the required `company_id` UUID in the query string and `multipart/form-data` with the same required fields as user creation. Optional fields are `company_ids` and `permission_ids` (repeat the field name for each UUID), `status`, `phone_number`, and `image`. Keep `company_id`, `id`, `actor_id` and `created_by` out of the form body. This endpoint does not accept a direct `profile_url`: if `image` is supplied, the backend uploads it and stores the URL; otherwise `profile_url` is null. The selected query company determines the upload path. Valid images are JPEG, PNG or WebP up to 5 MB. It requires a configured public Supabase bucket. Success returns 201 and the same user object. Upload is external to the database transaction and failed cleanup can leave orphaned objects.

### `GET /users`

Requires `users.view` and the `company_id` query parameter. The paginated response contains users with an active membership in that company. Optional filters are `status` and `role_id`. Each returned user object shows the selected company. A missing or malformed company UUID returns 422. An inaccessible company returns 404.

### `GET /users/{user_id}`

Requires `users.view`. The path value is the internal user UUID, not the login `user_id`. Returns one user object with memberships visible to the caller. The backend requires a shared active company for ordinary callers. An inaccessible user UUID returns 404.

### `PATCH /users/{user_id}`

Requires `users.manage`; path ID is the internal UUID. Send any of `user_id` (the login ID), `name`, `phone_number`, `profile_url`, `role_id`, `company_ids`, `permission_ids` or `status`. Omitted fields keep their current values. Send null to clear `phone_number` or `profile_url`. Password changes use the signed-in user's password endpoint.

A caller with `users.manage` can edit an ordinary user's profile when they can access all of the target's active memberships. Changing login ID, companies, permissions, role or status requires super-admin. A duplicate login ID returns 409.

Send the full desired list in `company_ids`. The API activates selected companies and deactivates omitted memberships. Send `[]` to revoke all explicit company memberships. Only distinct active company UUIDs are accepted. The built-in super-admin role grants access to all active companies independently of explicit memberships. When assigning a company-owned role in the same request, include its company in the final membership list.

Send the full desired permission UUID list in `permission_ids`. Send `[]` to clear explicit permissions. Updates are atomic and return the updated user object, including the visible company memberships and assigned permission objects.

### `PATCH /users/{user_id}/permissions`

Super-admin only. Send `{"permission_ids": ["<permission_uuid>"]}` to replace the target user's shared permission set. Send `[]` to clear ordinary-user grants. Returns 200 with the updated user object. Super-admin effective permissions follow the built-in role.

### `PUT /users/{user_id}/memberships?company_id=<company_uuid>`

Super-admin only. Send `{"status": "active"}` to grant access or `{"status": "inactive"}` to revoke it. Returns 200 with `id`, `user_id`, `company_id`, `status`, `created_at` and `updated_at`. Repeated requests update the same membership. Revocation takes effect on the next company-scoped request.

## Permissions

### `GET /permissions`

Requires `permissions.view`; paginated. Returns active, visible permission objects. Permission records are introduced via manual migrations; there is no permission creation endpoint.

## Login history

### `GET /logins`

Requires `logins.view` and the `company_id` query parameter. Each paginated item has `id`, `user_id` (internal UUID), `company_id`, `login_at` and `daily_login_count` (the number of successful logins for that user and UTC day). New successful logins are recorded once with a null `company_id`. The selected company report includes global sign-ins for its current active members plus historical sign-ins recorded for that company. Failed attempts are counted by the rate limiter.

### `GET /logins/first`

Requires `logins.view` and the `company_id` query parameter. Each paginated item has `user_id`, the selected `company_id` and `first_login_at`, the earliest successful login visible in that company report. Company scope is the same as `/logins`.


## System scheduler

### `POST /system/expire-access-tokens`

System-only; requires `Authorization: Bearer <SYSTEM_TOKEN>`, not a user cookie or CSRF header. No request body. Schedule at 05:00 in `Asia/Kolkata` (`0 5 * * *`). Returns 200 with `data.cutoff_at` (UTC timestamp) and `data.timezone` (`Asia/Kolkata`). Requests before 05:00 report the previous day's cutoff. Repeated calls are safe. Tokens issued before the latest cutoff are rejected independently of the scheduler, so a late call does not revoke post-cutoff logins. Missing or invalid bearer token returns 401; an unconfigured/short server token returns 503.
