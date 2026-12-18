# Request and response examples

All paths are relative to `/api/v1`. UUIDs, credentials, CSRF values and URLs below are illustrative. Protected requests need the login cookie; protected POST and PATCH requests also need `X-CSRF-Token`. See [common conventions](common.md) and [endpoint contracts](access.md) for access rules and validation.
## `GET /health`

**Request:** No request body. Replace path placeholders with actual UUIDs.

**Sample response â€” HTTP 200:**

```json
{
  "success": true,
  "message": "Service is healthy",
  "data": {
    "status": "ok"
  },
  "error": null,
  "meta": null
}
```

## `POST /auth/login`

**Request body:**

```json
{
  "company_id": "11111111-1111-4111-8111-111111111111",
  "user_id": "operator1",
  "password": "example-password"
}
```

A successful response also sets the `access_token` HttpOnly cookie.

**Sample response â€” HTTP 200:**

```json
{
  "success": true,
  "message": "Login successful",
  "data": {
    "user": {
      "id": "33333333-3333-4333-8333-333333333333",
      "company_id": "11111111-1111-4111-8111-111111111111",
      "user_id": "operator1",
      "name": "Operator",
      "role": {
        "id": "22222222-2222-4222-8222-222222222222",
        "role_name": "Manager",
        "status": "active",
        "superior_role_ids": []
      },
      "permissions": [
        {
          "id": "44444444-4444-4444-8444-444444444444",
          "display_name": "View users",
          "code": "users.view",
          "is_visible": true,
          "status": "active"
        }
      ],
      "status": "active",
      "phone_number": null,
      "profile_url": null
    },
    "permissions": [
      {
        "id": "44444444-4444-4444-8444-444444444444",
        "display_name": "View users",
        "code": "users.view",
        "is_visible": true,
        "status": "active"
      }
    ],
    "csrf_token": "example-csrf-token"
  },
  "error": null,
  "meta": null
}
```

## `POST /auth/change-password`

**Request body:**

```json
{
  "current_password": "old-password",
  "new_password": "new-password"
}
```

**Sample response â€” HTTP 200:**

```json
{
  "success": true,
  "message": "Password changed; please sign in again",
  "data": null,
  "error": null,
  "meta": null
}
```

## `POST /companies`

**Request body:**

```json
{
  "company_name": "Arkah"
}
```

**Sample response â€” HTTP 201:**

```json
{
  "success": true,
  "message": "Company created",
  "data": {
    "id": "11111111-1111-4111-8111-111111111111",
    "company_name": "Arkah",
    "phone_number": null,
    "address": null,
    "gstin": null,
    "pan": null,
    "status": "active"
  },
  "error": null,
  "meta": null
}
```

## `POST /roles`

**Request body:**

```json
{
  "role_name": "Manager",
  "superior_role_ids": []
}
```

**Sample response â€” HTTP 201:**

```json
{
  "success": true,
  "message": "Role created",
  "data": {
    "id": "22222222-2222-4222-8222-222222222222",
    "role_name": "Manager",
    "status": "active",
    "superior_role_ids": []
  },
  "error": null,
  "meta": null
}
```

## `GET /roles?page=1&page_size=20`

**Request:** No request body. Replace path placeholders with actual UUIDs.

**Sample response â€” HTTP 200:**

```json
{
  "success": true,
  "message": "Roles retrieved",
  "data": [
    {
      "id": "22222222-2222-4222-8222-222222222222",
      "role_name": "Manager",
      "status": "active",
      "superior_role_ids": []
    }
  ],
  "error": null,
  "meta": {
    "pagination": {
      "page": 1,
      "page_size": 20,
      "total_items": 1,
      "total_pages": 1,
      "has_next": false,
      "has_previous": false
    }
  }
}
```

## `GET /roles/{role_id}`

**Request:** No request body. Replace path placeholders with actual UUIDs.

**Sample response â€” HTTP 200:**

```json
{
  "success": true,
  "message": "Role retrieved",
  "data": {
    "id": "22222222-2222-4222-8222-222222222222",
    "role_name": "Manager",
    "status": "active",
    "superior_role_ids": []
  },
  "error": null,
  "meta": null
}
```

## `PATCH /roles/{role_id}`

**Request body:**

```json
{
  "role_name": "Senior Manager",
  "superior_role_ids": []
}
```

**Sample response â€” HTTP 200:**

```json
{
  "success": true,
  "message": "Role updated",
  "data": {
    "id": "22222222-2222-4222-8222-222222222222",
    "role_name": "Senior Manager",
    "status": "active",
    "superior_role_ids": []
  },
  "error": null,
  "meta": null
}
```

## `POST /users`

**Request body:**

```json
{
  "user_id": "operator1",
  "name": "Operator",
  "password": "example-password",
  "role_id": "22222222-2222-4222-8222-222222222222",
  "permission_ids": [
    "44444444-4444-4444-8444-444444444444"
  ]
}
```

**Sample response â€” HTTP 201:**

```json
{
  "success": true,
  "message": "User created",
  "data": {
    "id": "33333333-3333-4333-8333-333333333333",
    "company_id": "11111111-1111-4111-8111-111111111111",
    "user_id": "operator1",
    "name": "Operator",
    "role": {
      "id": "22222222-2222-4222-8222-222222222222",
      "role_name": "Manager",
      "status": "active",
      "superior_role_ids": []
    },
    "permissions": [
      {
        "id": "44444444-4444-4444-8444-444444444444",
        "display_name": "View users",
        "code": "users.view",
        "is_visible": true,
        "status": "active"
      }
    ],
    "status": "active",
    "phone_number": null,
    "profile_url": null
  },
  "error": null,
  "meta": null
}
```

## `POST /users/with-profile`

**Request:** `multipart/form-data` fields (not JSON):

```text
user_id: operator1
name: Operator
password: example-password
role_id: 22222222-2222-4222-8222-222222222222
permission_ids: 44444444-4444-4444-8444-444444444444
image: <JPEG, PNG or WebP file>
```

`image` and `permission_ids` are optional; repeat `permission_ids` for multiple values. Do not send `company_id`.

**Sample response â€” HTTP 201:**

```json
{
  "success": true,
  "message": "User created",
  "data": {
    "id": "33333333-3333-4333-8333-333333333333",
    "company_id": "11111111-1111-4111-8111-111111111111",
    "user_id": "operator1",
    "name": "Operator",
    "role": {
      "id": "22222222-2222-4222-8222-222222222222",
      "role_name": "Manager",
      "status": "active",
      "superior_role_ids": []
    },
    "permissions": [
      {
        "id": "44444444-4444-4444-8444-444444444444",
        "display_name": "View users",
        "code": "users.view",
        "is_visible": true,
        "status": "active"
      }
    ],
    "status": "active",
    "phone_number": null,
    "profile_url": "https://example.supabase.co/storage/v1/object/public/avatars/profiles/example.png"
  },
  "error": null,
  "meta": null
}
```

## `GET /users?page=1&page_size=20`

**Request:** No request body. Replace path placeholders with actual UUIDs.

**Sample response â€” HTTP 200:**

```json
{
  "success": true,
  "message": "Users retrieved",
  "data": [
    {
      "id": "33333333-3333-4333-8333-333333333333",
      "company_id": "11111111-1111-4111-8111-111111111111",
      "user_id": "operator1",
      "name": "Operator",
      "role": {
        "id": "22222222-2222-4222-8222-222222222222",
        "role_name": "Manager",
        "status": "active",
        "superior_role_ids": []
      },
      "permissions": [
        {
          "id": "44444444-4444-4444-8444-444444444444",
          "display_name": "View users",
          "code": "users.view",
          "is_visible": true,
          "status": "active"
        }
      ],
      "status": "active",
      "phone_number": null,
      "profile_url": null
    }
  ],
  "error": null,
  "meta": {
    "pagination": {
      "page": 1,
      "page_size": 20,
      "total_items": 1,
      "total_pages": 1,
      "has_next": false,
      "has_previous": false
    }
  }
}
```

## `GET /users/{user_id}`

**Request:** No request body. Replace path placeholders with actual UUIDs.

**Sample response â€” HTTP 200:**

```json
{
  "success": true,
  "message": "User retrieved",
  "data": {
    "id": "33333333-3333-4333-8333-333333333333",
    "company_id": "11111111-1111-4111-8111-111111111111",
    "user_id": "operator1",
    "name": "Operator",
    "role": {
      "id": "22222222-2222-4222-8222-222222222222",
      "role_name": "Manager",
      "status": "active",
      "superior_role_ids": []
    },
    "permissions": [
      {
        "id": "44444444-4444-4444-8444-444444444444",
        "display_name": "View users",
        "code": "users.view",
        "is_visible": true,
        "status": "active"
      }
    ],
    "status": "active",
    "phone_number": null,
    "profile_url": null
  },
  "error": null,
  "meta": null
}
```

## `PATCH /users/{user_id}`

**Request body:**

```json
{
  "name": "Updated Operator"
}
```

**Sample response â€” HTTP 200:**

```json
{
  "success": true,
  "message": "User updated",
  "data": {
    "id": "33333333-3333-4333-8333-333333333333",
    "company_id": "11111111-1111-4111-8111-111111111111",
    "user_id": "operator1",
    "name": "Updated Operator",
    "role": {
      "id": "22222222-2222-4222-8222-222222222222",
      "role_name": "Manager",
      "status": "active",
      "superior_role_ids": []
    },
    "permissions": [
      {
        "id": "44444444-4444-4444-8444-444444444444",
        "display_name": "View users",
        "code": "users.view",
        "is_visible": true,
        "status": "active"
      }
    ],
    "status": "active",
    "phone_number": null,
    "profile_url": null
  },
  "error": null,
  "meta": null
}
```

## `GET /permissions?page=1&page_size=20`

**Request:** No request body. Replace path placeholders with actual UUIDs.

**Sample response â€” HTTP 200:**

```json
{
  "success": true,
  "message": "Resources retrieved successfully",
  "data": [
    {
      "id": "44444444-4444-4444-8444-444444444444",
      "display_name": "View users",
      "code": "users.view",
      "is_visible": true,
      "status": "active"
    }
  ],
  "error": null,
  "meta": {
    "pagination": {
      "page": 1,
      "page_size": 20,
      "total_items": 1,
      "total_pages": 1,
      "has_next": false,
      "has_previous": false
    }
  }
}
```

## `GET /logins?page=1&page_size=20`

**Request:** No request body. Replace path placeholders with actual UUIDs.

**Sample response â€” HTTP 200:**

```json
{
  "success": true,
  "message": "Logins retrieved",
  "data": [
    {
      "id": "55555555-5555-4555-8555-555555555555",
      "user_id": "33333333-3333-4333-8333-333333333333",
      "company_id": "11111111-1111-4111-8111-111111111111",
      "login_at": "2026-12-18T10:30:00Z",
      "daily_login_count": 1
    }
  ],
  "error": null,
  "meta": {
    "pagination": {
      "page": 1,
      "page_size": 20,
      "total_items": 1,
      "total_pages": 1,
      "has_next": false,
      "has_previous": false
    }
  }
}
```

## `GET /logins/first?page=1&page_size=20`

**Request:** No request body. Replace path placeholders with actual UUIDs.

**Sample response â€” HTTP 200:**

```json
{
  "success": true,
  "message": "First logins retrieved",
  "data": [
    {
      "user_id": "33333333-3333-4333-8333-333333333333",
      "company_id": "11111111-1111-4111-8111-111111111111",
      "first_login_at": "2026-12-18T10:30:00Z"
    }
  ],
  "error": null,
  "meta": {
    "pagination": {
      "page": 1,
      "page_size": 20,
      "total_items": 1,
      "total_pages": 1,
      "has_next": false,
      "has_previous": false
    }
  }
}
```

## Example error response

A missing or invalid session can return HTTP 401:

```json
{
  "success": false,
  "message": "Authentication required",
  "data": null,
  "error": {
    "code": "HTTP_401",
    "details": []
  },
  "meta": null
}
```

## `POST /system/expire-access-tokens`

**Request:** No body. Send `Authorization: Bearer <SYSTEM_TOKEN>` from the external scheduler.

**Sample response — HTTP 200:**

```json
{
  "success": true,
  "message": "Daily session cutoff enforced",
  "data": {"cutoff_at": "2026-12-17T23:30:00Z", "timezone": "Asia/Kolkata"},
  "error": null,
  "meta": null
}
```
