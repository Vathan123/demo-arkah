# Request and response examples

All paths are relative to `/api/v1`. UUIDs, credentials, CSRF values and URLs below are illustrative. Protected requests need the login cookie and protected writes also need `X-CSRF-Token`. See [common conventions](common.md) and [endpoint contracts](access.md) for access rules and validation.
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
  "user_id": "operator1",
  "password": "example-password"
}
```

A successful response sets `lt_access` and `lt_refresh` HttpOnly cookies and a readable `lt_csrf` cookie.

**Sample response â€” HTTP 200:**

```json
{
  "success": true,
  "message": "Login successful",
  "data": {
    "user": {
      "id": "33333333-3333-4333-8333-333333333333",
      "company_id": "11111111-1111-4111-8111-111111111111",
      "company_name": "Arkah",
      "companies": [{"id": "11111111-1111-4111-8111-111111111111", "company_name": "Arkah"}],
      "user_id": "operator1",
      "name": "Operator",
      "role": {
        "id": "22222222-2222-4222-8222-222222222222",
        "company_id": "11111111-1111-4111-8111-111111111111",
        "role_name": "Manager",
        "status": "active",
        "superior_role_ids": []
      },
      "status": "active",
      "phone_number": null,
      "profile_url": null
    },
    "permissions": [
      "users.view"
    ]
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

## `GET /companies?page=1&page_size=20`

**Request:** No body. Optional query filter `status=active` or `status=inactive`.

**Sample response (HTTP 200)**

```json
{
  "success": true,
  "message": "Resources retrieved successfully",
  "data": [
    {
      "id": "11111111-1111-4111-8111-111111111111",
      "company_name": "Arkah",
      "phone_number": null,
      "address": null,
      "gstin": null,
      "pan": null,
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

## `POST /roles?company_id=11111111-1111-4111-8111-111111111111`

**Request body:**

```json
{
  "role_name": "Manager",
  "superior_role_ids": [],
  "permission_ids": [
    "44444444-4444-4444-8444-444444444444"
  ]
}
```

**Sample response â€” HTTP 201:**

```json
{
  "success": true,
  "message": "Role created",
  "data": {
    "id": "22222222-2222-4222-8222-222222222222",
    "company_id": "11111111-1111-4111-8111-111111111111",
    "role_name": "Manager",
    "status": "active",
    "superior_role_ids": []
  },
  "error": null,
  "meta": null
}
```

## `GET /roles?company_id=11111111-1111-4111-8111-111111111111&page=1&page_size=20`

**Request:** No request body. Replace path placeholders with actual UUIDs.

**Sample response â€” HTTP 200:**

```json
{
  "success": true,
  "message": "Roles retrieved",
  "data": [
    {
      "id": "22222222-2222-4222-8222-222222222222",
      "company_id": "11111111-1111-4111-8111-111111111111",
      "role_name": "Manager",
      "status": "active",
      "superior_role_ids": [],
      "default_permissions": [
        {
          "id": "44444444-4444-4444-8444-444444444444",
          "display_name": "View users",
          "code": "users.view",
          "is_visible": true,
          "status": "active"
        }
      ]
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
    "company_id": "11111111-1111-4111-8111-111111111111",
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
    "company_id": "11111111-1111-4111-8111-111111111111",
    "role_name": "Senior Manager",
    "status": "active",
    "superior_role_ids": []
  },
  "error": null,
  "meta": null
}
```

## `POST /users?company_id=11111111-1111-4111-8111-111111111111`

**Request body:**

```json
{
  "user_id": "operator1",
  "name": "Operator",
  "password": "example-password",
  "role_id": "22222222-2222-4222-8222-222222222222",
  "company_ids": ["11111111-1111-4111-8111-111111111111", "66666666-6666-4666-8666-666666666666"],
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
    "companies": [{"id": "11111111-1111-4111-8111-111111111111", "company_name": "Arkah"}, {"id": "66666666-6666-4666-8666-666666666666", "company_name": "Arkah West"}],
    "user_id": "operator1",
    "name": "Operator",
    "role": {
      "id": "22222222-2222-4222-8222-222222222222",
      "company_id": "11111111-1111-4111-8111-111111111111",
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

## `POST /users/with-profile?company_id=11111111-1111-4111-8111-111111111111`

**Request:** `multipart/form-data` fields (not JSON):

```text
user_id: operator1
name: Operator
password: example-password
role_id: 22222222-2222-4222-8222-222222222222
company_ids: 11111111-1111-4111-8111-111111111111
company_ids: 66666666-6666-4666-8666-666666666666
permission_ids: 44444444-4444-4444-8444-444444444444
image: <JPEG, PNG or WebP file>
```

The `image`, `company_ids` and `permission_ids` fields are optional. Repeat the field name for each company or permission UUID. Send the selected `company_id` in the query string. Multi-company creation requires super-admin.

**Sample response â€” HTTP 201:**

```json
{
  "success": true,
  "message": "User created",
  "data": {
    "id": "33333333-3333-4333-8333-333333333333",
    "company_id": "11111111-1111-4111-8111-111111111111",
    "companies": [{"id": "11111111-1111-4111-8111-111111111111", "company_name": "Arkah"}, {"id": "66666666-6666-4666-8666-666666666666", "company_name": "Arkah West"}],
    "user_id": "operator1",
    "name": "Operator",
    "role": {
      "id": "22222222-2222-4222-8222-222222222222",
      "company_id": "11111111-1111-4111-8111-111111111111",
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

## `GET /users?company_id=11111111-1111-4111-8111-111111111111&page=1&page_size=20`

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
      "companies": [{"id": "11111111-1111-4111-8111-111111111111", "company_name": "Arkah"}],
      "user_id": "operator1",
      "name": "Operator",
      "role": {
        "id": "22222222-2222-4222-8222-222222222222",
        "company_id": "11111111-1111-4111-8111-111111111111",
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
    "companies": [{"id": "11111111-1111-4111-8111-111111111111", "company_name": "Arkah"}],
    "user_id": "operator1",
    "name": "Operator",
    "role": {
      "id": "22222222-2222-4222-8222-222222222222",
      "company_id": "11111111-1111-4111-8111-111111111111",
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
  "name": "Updated Operator",
  "phone_number": "+919876543210",
  "profile_url": "https://example.com/profiles/operator.jpg",
  "company_ids": [
    "11111111-1111-4111-8111-111111111111"
  ],
  "permission_ids": [
    "44444444-4444-4444-8444-444444444444"
  ]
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
    "companies": [{"id": "11111111-1111-4111-8111-111111111111", "company_name": "Arkah"}],
    "user_id": "operator1",
    "name": "Updated Operator",
    "role": {
      "id": "22222222-2222-4222-8222-222222222222",
      "company_id": "11111111-1111-4111-8111-111111111111",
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
    "phone_number": "+919876543210",
    "profile_url": "https://example.com/profiles/operator.jpg"
  },
  "error": null,
  "meta": null
}
```

## `PATCH /users/{user_id}/permissions`

Send the replacement permission UUIDs as a super-admin.

```json
{"permission_ids": ["44444444-4444-4444-8444-444444444444"]}
```

HTTP 200 returns the updated user object in `data` with the same shape as `PATCH /users/{user_id}`. An empty list clears the user's explicit assignments.

## `PUT /users/{user_id}/memberships?company_id=11111111-1111-4111-8111-111111111111`

Send `{"status": "active"}` to grant access or `{"status": "inactive"}` to revoke it.

```json
{
  "success": true,
  "message": "Company membership updated",
  "data": {
    "id": "55555555-5555-4555-8555-555555555555",
    "user_id": "33333333-3333-4333-8333-333333333333",
    "company_id": "11111111-1111-4111-8111-111111111111",
    "status": "active",
    "created_at": "2026-12-18T12:00:00Z",
    "updated_at": "2026-12-18T12:00:00Z"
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

## `GET /logins?company_id=11111111-1111-4111-8111-111111111111&page=1&page_size=20`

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

## `GET /logins/first?company_id=11111111-1111-4111-8111-111111111111&page=1&page_size=20`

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

## `POST /auth/refresh`

**Request:** No body; send the `lt_refresh` and `lt_csrf` cookies and the matching `X-CSRF-Token` header.

**Sample response — HTTP 200:**

```json
{"success": true, "message": "Session refreshed", "data": null, "error": null, "meta": null}
```

All three cookies are rotated in the response.

## `POST /auth/logout`

**Request:** No body; send the `lt_refresh` and `lt_csrf` cookies and the matching `X-CSRF-Token` header.

**Sample response — HTTP 200:**

```json
{"success": true, "message": "Logged out successfully", "data": null, "error": null, "meta": null}
```

The response clears all three authentication cookies.


## `GET /roles/{role_id}/default-permissions`

**Request:** No request body. Use the role UUID and optional `page` and `page_size` query parameters.

**Sample response (HTTP 200)**

```json
{"success":true,"message":"Resources retrieved successfully","data":[{"id":"44444444-4444-4444-8444-444444444444","code":"users.view","display_name":"View users","is_visible":true,"status":"active"}],"error":null,"meta":{"pagination":{"page":1,"page_size":20,"total_items":1,"total_pages":1,"has_next":false,"has_previous":false}}}
```


## Masters examples

All Masters paths require the login cookie; protected writes also require `X-CSRF-Token`. Company-scoped creates and lists use `?company_id=<company_uuid>`. See [the Masters contract](masters.md) for every endpoint and rule.

### `POST /masters/customers?company_id=<company_uuid>`

Create a lead. The backend generates `customer_code` per company:

```json
{"type": "lead", "customer_name": "Acme Lead", "phone_number": "9876543210"}
```

Sample response (HTTP 201):

```json
{"success":true,"message":"Customer created","data":{"id":"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa","company_id":"11111111-1111-4111-8111-111111111111","status":"active","created_at":"2026-01-01T10:00:00Z","updated_at":"2026-01-01T10:00:00Z","phone_number":"9876543210","email":null,"pan":null,"gstin":null,"registration_type":null,"address":null,"state":null,"pincode":null,"customer_name":"Acme Lead","customer_code":"CUST-001","type":"lead"},"error":null,"meta":null}
```

Create a completed customer directly:

```json
{"type": "customer", "customer_name": "Acme Traders", "phone_number": "9876543210", "registration_type": "registered", "gstin": "abcde1234f", "address": "10 Main Road", "state": "Tamil Nadu", "pincode": "600001"}
```

`gstin` is stored uppercase. Supply it for `registered`; omit it for `unregistered`.

### `PATCH /masters/customers/{customer_id}/convert`

Complete the lead and set `type=customer`:

```json
{"registration_type": "unregistered", "address": "10 Main Road", "state": "Tamil Nadu", "pincode": "600001"}
```

The generated `customer_code` does not change. Missing fields return 422 and leave the lead unchanged.

### `POST /masters/items?company_id=<company_uuid>`

Create a temporary item:

```json
{"type": "temp", "item_name": "Bolt", "hsn": "73181500", "item_type": "product", "type_of_supply": "goods", "uom": "each", "is_stock_item": false}
```

Create a main item directly or complete a conversion with `PATCH /masters/items/{item_id}/convert`:

```json
{"type": "main", "item_name": "Bolt", "hsn": "73181500", "item_type": "product", "type_of_supply": "goods", "uom": "each", "is_stock_item": true, "item_code": "BOLT-1", "taxability": "taxable", "gst": "18", "brand": "Acme", "category": "Fasteners"}
```

Main items require `item_code`, `taxability`, `gst`, `brand` and `category`. `taxability` and `gst` are text. Item codes are unique within a company case-insensitively.

### Item images

JSON create or patch can set `image_url` to an HTTPS URL. For uploaded files, send `multipart/form-data` to `POST /masters/items/with-image?company_id=<company_uuid>` with the item fields plus an `image` file, or to `PATCH /masters/items/{item_id}/image` with only `image`. The upload uses the configured public Supabase bucket and sets `image_url` to the returned URL.

### `POST /masters/suppliers?company_id=<company_uuid>`

```json
{"supplier_name": "Supply Co", "phone_number": "9876543210", "registration_type": "unregistered", "address": "20 Main Road", "state": "Tamil Nadu", "pincode": "600001"}
```

### `POST /masters/facilities?company_id=<company_uuid>`

```json
{"facility_name": "Warehouse One", "type": "warehouse", "address": "30 Main Road"}
```

Facility names are unique within a company case-insensitively. Allowed types are `warehouse` and `store`.

### Master lists

`GET /masters/{customers|items|suppliers|facilities}?company_id=<company_uuid>` returns the shared paginated envelope. Optional `status=active|inactive` filters status and optional `search` matches name, plus item code for items. Customer lists also accept `type=lead|customer`; item lists accept `type=temp|main`. Omit `status` to see both statuses.

Stock endpoint examples and lifecycle rules are documented in [the Stock contract](stock.md). Stock reads require `stock.view`; writes require `stock.manage`.
