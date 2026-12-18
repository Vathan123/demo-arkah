# Authentication and access API contracts

See [request and response examples](examples.md) for every endpoint. All paths are relative to `/api/v1`. Unless stated otherwise, requests are JSON and protected writes need both the access cookie and `X-CSRF-Token`. See [common conventions](common.md) for envelopes and pagination. Fields named `id`, `company_id`, `role_id`, `permission_ids` and path IDs are UUID strings; the login `user_id` is a separate string.

## Health

### `GET /health`

Public. Returns HTTP 200 with `data: {"status": "ok"}`. It tests API liveness and does not check PostgreSQL.

## Authentication

### `POST /auth/login`

Public. Request:

```json
{"company_id": "11111111-1111-4111-8111-111111111111", "user_id": "operator1", "password": "example-password"}
```

All three fields are required; `user_id` is 1Ã¢â‚¬â€œ100 characters and password is 1Ã¢â‚¬â€œ256 characters. The selected user, company and role must be active. Success returns HTTP 200, sets an HttpOnly `access_token` cookie, and returns `data` containing `user` (the user object described below), `permissions` (effective active permission objects), and `csrf_token` (string). For a super-admin, effective permissions contain all active permissions. Login failures are generic. Account and IP throttling can return 429; see [common conventions](common.md).

### `POST /auth/change-password`

Signed-in user only. Request: `{"current_password": "old-password", "new_password": "new-password"}`. Both are required; the new password must be at most 72 UTF-8 bytes and nonempty. It only changes the session user's password. Success returns 200 with `data: null`; existing access tokens are invalidated and the user must sign in again. Incorrect current password returns 400. No forgotten-password endpoint exists.

## Companies

### `POST /companies`

Super-admin only. Required: `company_name` (1Ã¢â‚¬â€œ200 characters). Optional: `phone_number` (up to 32), `address` (up to 500), `gstin` and `pan` (up to 32 each), and `status` (defaults to `active`). The optional text fields may be null. Success returns 201 with `data` containing `id` and all these fields.

## Roles

### `POST /roles`

Requires `roles.manage`. Request example:

```json
{"role_name": "Manager", "superior_role_ids": [], "status": "active"}
```

`role_name` is required (1Ã¢â‚¬â€œ100 characters) and globally unique. `superior_role_ids` is an optional list of existing role UUIDs, default `[]`; duplicates are rejected. `status` defaults to `active`. Returns 201 with a role object: `id`, `role_name`, `status`, `superior_role_ids`.

### `GET /roles` and `GET /roles/{role_id}`

Require `roles.view`. List is paginated; detail returns a single role object.

### `PATCH /roles/{role_id}`

Requires `roles.manage`. Send any of `role_name`, `status`, and `superior_role_ids`; supplied values cannot be null. `superior_role_ids` replaces the existing list; send `[]` to remove all superior roles. IDs must exist and be unique, and the relationship must not create a cycle. Returns the updated role. The super-admin role cannot be modified. Roles are shared across companies.

## Users

### `POST /users`

Requires `users.manage`. Example:

```json
{"user_id": "operator1", "name": "Operator", "password": "example-password", "role_id": "22222222-2222-4222-8222-222222222222", "permission_ids": [], "status": "active", "phone_number": null, "profile_url": null}
```

Required: `user_id` (1Ã¢â‚¬â€œ100 characters), `name` (1Ã¢â‚¬â€œ200), `password` (nonempty and at most 72 UTF-8 bytes), and active `role_id`. Optional: `permission_ids` (array of distinct, active permission UUIDs, default `[]`), `status` (default `active`), `phone_number` (up to 32 characters or null), and `profile_url` (up to 2048 characters or null). Unknown fields are rejected. The `user_id` is unique within the caller's company. Company is derived from the session; do not send `company_id`. Only a super-admin may assign the super-admin role. Success returns 201 with a user object.

A user object has `id`, `company_id`, `user_id`, `name`, `role` (the role object), `permissions` (assigned permission objects), `status`, `phone_number`, and `profile_url`. It never includes the password hash. A permission object has `id`, `display_name`, `code`, `is_visible`, and `status`.

### `POST /users/with-profile`

Requires `users.manage`. Send `multipart/form-data` with the same required fields as user creation. Optional fields are `permission_ids` (repeated form fields), `status`, `phone_number`, and `image`. Do not send `company_id`, `id`, `actor_id` or `created_by`. This endpoint does not accept a direct `profile_url`: if `image` is supplied, the backend uploads it and stores the URL; otherwise `profile_url` is null. Valid images are JPEG, PNG or WebP up to 5 MB. It requires a configured public Supabase bucket. Success returns 201 and the same user object. Upload is external to the database transaction and failed cleanup can leave orphaned objects.

### `GET /users`

Requires `users.view`; paginated. Optional filters: `status` and `role_id`. Returns user objects. Ordinary users see their company; super-admins can see all companies.

### `GET /users/{user_id}`

Requires `users.view`. The path value is the internal user UUID, not the login `user_id`. Returns one user object. Company scoping applies.

### `PATCH /users/{user_id}`

Requires `users.manage`; path ID is the internal UUID. Accepted fields are `name`, `role_id`, `permission_ids`, `status`; supplied values cannot be null. Permission IDs replace the user's assignments. Non-super-admins cannot assign permissions they do not possess or modify a super-admin user. Returns the updated user object.

## Permissions

### `GET /permissions`

Requires `permissions.view`; paginated. Returns active, visible permission objects. Permission records are introduced via manual migrations; there is no permission creation endpoint.

## Login history

### `GET /logins`

Requires `logins.view`; paginated. Each item has `id`, `user_id` (internal UUID), `company_id`, `login_at` and `daily_login_count` (the number of successful logins for that user and UTC day). Failed attempts are not individual audit events. Ordinary users are company-scoped; super-admins see all companies.

### `GET /logins/first`

Requires `logins.view`; paginated. Each item has `user_id`, `company_id` and `first_login_at`, the earliest recorded successful login for that user and company. Company scope is the same as `/logins`.


## System scheduler

### `POST /system/expire-access-tokens`

System-only; requires `Authorization: Bearer <SYSTEM_TOKEN>`, not a user cookie or CSRF header. No request body. Schedule at 05:00 in `Asia/Kolkata` (`0 5 * * *`). Returns 200 with `data.cutoff_at` (UTC timestamp) and `data.timezone` (`Asia/Kolkata`). Requests before 05:00 report the previous day's cutoff. Repeated calls are safe. Tokens issued before the latest cutoff are rejected independently of the scheduler, so a late call does not revoke post-cutoff logins. Missing or invalid bearer token returns 401; an unconfigured/short server token returns 503.
