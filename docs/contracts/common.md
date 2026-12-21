# Common API conventions

## Authentication and session

Login sets `lt_access` and `lt_refresh` as HttpOnly cookies and `lt_csrf` as a JavaScript-readable cookie. Tokens are not returned in login JSON. For protected writes, read `lt_csrf` and send it as `X-CSRF-Token`; always include credentials. `POST /auth/refresh` uses `lt_refresh` and requires the CSRF cookie and matching header, then rotates all three cookies. Refresh and logout work without an access cookie. Logout revokes the current server-side session and clears all three cookies. Health and login are public; the scheduler uses its separate system bearer token. All other protected endpoints require `lt_access`. The backend verifies current account status and authorization from the database. Cookies are host-only: a frontend on another host cannot read the API host's CSRF cookie; use a same-origin reverse proxy or a shared host arrangement. Browser cross-site cookie restrictions may also apply.

Company-scoped creates and lists require a `company_id` query UUID. User creation accepts company selection in the query string and derives the acting user from the session. GET and PATCH by record UUID resolve company access from the database. Login uses a globally unique `user_id` and does not accept a company ID. `user_id` on login or creation means the human-entered login ID; `id` and path user IDs are UUIDs.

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

Rate-limited login responds with code `RATE_LIMITED`, a `Retry-After` header in seconds, and `meta.retry_after_seconds`. Access and refresh tokens, CSRF tokens, and password hashes are not included in returned login JSON.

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
| `masters.view` | List and view customers, items, suppliers and facilities |
| `masters.manage` | Create, update, convert and upload item images for Masters records |

The super-admin role bypasses these permission checks, may create companies and may assign the super-admin role. Ordinary users can grant only active permissions they possess. Ordinary roles are company-owned. The built-in super-admin role is global. Superior-role relationships do not grant permissions. Ordinary users can select an active company they belong to. Super-admins can select any active company. The same user permissions apply across companies.
