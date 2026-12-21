# Companies, roles and password changes

Paths below start with `/api/v1`. Send login cookies with authenticated requests. For POST requests, read `lt_csrf` from the cookie and send it as `X-CSRF-Token`. See [common conventions](common.md) for the response envelope and [full request and response examples](examples.md).

| Endpoint | Access | Request | Success |
| --- | --- | --- | --- |
| `GET /companies` | Authenticated | No body. Use `page`, `page_size` and optional `status=active` or `status=inactive`. | 200. Paginated companies ordered by name then UUID. Ordinary users see their active companies. Super-admins see both statuses by default. |
| `POST /companies` | Super-admin | JSON with required `company_name` and optional `phone_number`, `address`, `gstin`, `pan` and `status`. Status defaults to `active`. | 201. Company record with its generated UUID. |
| `GET /roles/{role_id}/default-permissions` | `roles.view` | Role UUID in the path. No body. Supports `page` and `page_size`. | 200. Paginated default permission objects. Super-admin includes all active permissions. |
| `POST /roles` | `roles.manage` | Required `company_id` query UUID. JSON with `role_name` and a nonempty `permission_ids` array of distinct active permission UUIDs. Optional `superior_role_ids` and `status`. | 201. Created role. Fetch defaults using the role UUID. |
| `GET /roles` | `roles.view` | Required `company_id` query UUID. Supports `page` and `page_size`. | 200. Paginated roles, each with a `default_permissions` array. |
| `POST /auth/change-password` | Signed-in user | JSON with `current_password` and `new_password`. | 200. `data` is null. All existing sessions for the user become unusable. Sign in again. |

## Create a company

```json
{"company_name": "Arkah West", "status": "active"}
```

The response record includes `id`, `company_name`, `phone_number`, `address`, `gstin`, `pan` and `status`.

## Create and list roles

```json
{
  "role_name": "Operations",
  "permission_ids": ["44444444-4444-4444-8444-444444444444"],
  "superior_role_ids": [],
  "status": "active"
}
```

Use real permission UUIDs from `GET /api/v1/permissions`, which requires `permissions.view`. Only super-admins can select permissions beyond their own. Unknown, inactive or duplicate permission IDs return 422. A duplicate role name returns 409.

Each role in the list includes `id`, `company_id`, `role_name`, `status`, `superior_role_ids` and `default_permissions`. Each default permission contains `id`, `code`, `display_name`, `status` and `is_visible`. Default permissions are suggested selections for user setup. Assigned user permissions govern authorization.

## Change your password

```json
{"current_password": "example-current-password", "new_password": "example-new-password"}
```

An incorrect current password returns 400. The new password must be nonempty and at most 72 UTF-8 bytes. An invalid new password returns 422.
