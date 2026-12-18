# Common API conventions

## Authentication and session

All endpoints except health, login, and the system scheduler endpoint require a valid `access_token` HttpOnly cookie. The scheduler endpoint uses a separate system bearer token. Login returns a `csrf_token` in its JSON data and sets the cookie. Send the token in `X-CSRF-Token` for protected POST and PATCH requests; browsers must be configured to include cookies on requests. The backend verifies the current user, company, role and permissions from the database. The signed token itself is not encrypted.

A user-created record uses the authenticated user's company, including when a super-admin creates it. Do not send `company_id`, `id`, `actor_id` or `created_by` to user creation. Login is different: its company ID identifies the account before there is a session. `user_id` on login or creation means the human-entered login ID; `id` and path user IDs are UUIDs.

## Response envelope

Successful JSON response (HTTP 200 or 201):

```json
{"success": true, "message": "Resource retrieved", "data": {}, "error": null, "meta": null}
```

Error response:

```json
{"success": false, "message": "Permission denied", "data": null, "error": {"code": "HTTP_403", "details": []}, "meta": null}
```

Validation errors use `VALIDATION_ERROR` and include `field` and `message` details. Common HTTP status codes: 401 for unauthenticated or invalid credentials, 403 for denied access or invalid CSRF, 404 for missing or inaccessible resources, 409 for conflicts, 422 for invalid input, 429 for throttled login, 500 for unexpected errors, 502 for upload failures, and 503 when profile storage is not configured. Error text can differ by operation.

Rate-limited login responds with code `RATE_LIMITED`, a `Retry-After` header in seconds, and `meta.retry_after_seconds`. The JWT and password/hash are never included in returned user data; the JWT is set as a cookie.

## Pagination

List endpoints accept `page` (default 1, minimum 1) and `page_size` (default 20, range 1â€“100):

```json
{"success": true, "message": "Resources retrieved", "data": [], "error": null, "meta": {"pagination": {"page": 1, "page_size": 20, "total_items": 0, "total_pages": 0, "has_next": false, "has_previous": false}}}
```

`total_pages` is zero for no matching items; an out-of-range page returns an empty list with the requested page and actual counts. Results are ordered by UUID for users, roles and permissions, login-event UUID descending for `/logins`, and company/user UUID for `/logins/first`; UUID order should not be treated as creation-time order.

## Shared types and permissions

Database record and foreign-key IDs are UUID strings. `status` is `active` or `inactive`, defaulting to `active` on creation. Permission `is_visible` is boolean. Login timestamps are ISO 8601 timestamps; daily login totals use UTC.

| Permission | Access |
| --- | --- |
| `users.view` | List and view users |
| `users.manage` | Create and update users |
| `roles.view` | List and view roles |
| `roles.manage` | Create and update shared roles |
| `permissions.view` | List active, visible permissions |
| `logins.view` | View successful login events and first login |

The super-admin role bypasses these permission checks, may create companies and may assign the super-admin role. Ordinary users can grant only active permissions they possess. Roles are global; superior-role relationships currently do not grant permissions. Non-super-admin user and login queries are scoped to their company. Super-admins can read across companies; user creation always uses the caller's company.
