# Transfers API

Base path: `/api/v1/stock/transfers`

Permissions: `stock.view` for reads, `stock.manage` for writes. Requires login cookies; POST/PATCH require `X-CSRF-Token`.

## Create transfer

`POST /api/v1/stock/transfers?company_id=<uuid>` — creates a draft transfer and assigns a `TRS-YY-YY-NNN` number. Draft transfers do not change inventory.

Sample request:

```http
POST /api/v1/stock/transfers?company_id=11111111-1111-4111-8111-111111111111
Content-Type: application/json
X-CSRF-Token: <csrf-token>
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

```json
{
  "notes": "Move stock to the retail store",
  "items": [
    {
      "item_id": "33333333-3333-4333-8333-333333333333",
      "from_facility": "44444444-4444-4444-8444-444444444444",
      "to_facility": "55555555-5555-4555-8555-555555555555",
      "qty": "6.000"
    }
  ]
}
```

Response (HTTP 201):

```json
{
  "success": true,
  "message": "Transfer created",
  "data": {
    "id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
    "company_id": "11111111-1111-4111-8111-111111111111",
    "transfer_number": "TRS-26-27-001",
    "no_of_items": 1,
    "status": "DRAFT",
    "notes": "Move stock to the retail store",
    "items": [
      {
        "id": "ffffffff-ffff-4fff-8fff-ffffffffffff",
        "transfer_id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
        "item_id": "33333333-3333-4333-8333-333333333333",
        "from_facility": "44444444-4444-4444-8444-444444444444",
        "to_facility": "55555555-5555-4555-8555-555555555555",
        "qty": "6.000",
        "created_at": "2026-12-21T11:00:00Z",
        "updated_at": "2026-12-21T11:00:00Z"
      }
    ],
    "created_at": "2026-12-21T11:00:00Z",
    "updated_at": "2026-12-21T11:00:00Z"
  },
  "error": null,
  "meta": null
}
```

## List transfers

`GET /api/v1/stock/transfers?company_id=<uuid>` — paginated list. Optional filters: `status` (`DRAFT`, `SUBMITTED`), `page`, `page_size`.

Sample request:

```http
GET /api/v1/stock/transfers?company_id=11111111-1111-4111-8111-111111111111&status=DRAFT&page=1&page_size=20
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

Response (HTTP 200):

```json
{
  "success": true,
  "message": "Resources retrieved successfully",
  "data": [
    {
      "id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
      "company_id": "11111111-1111-4111-8111-111111111111",
      "transfer_number": "TRS-26-27-001",
      "no_of_items": 1,
      "status": "DRAFT",
      "notes": "Move stock to the retail store",
      "items": [
        {
          "id": "ffffffff-ffff-4fff-8fff-ffffffffffff",
          "transfer_id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
          "item_id": "33333333-3333-4333-8333-333333333333",
          "from_facility": "44444444-4444-4444-8444-444444444444",
          "to_facility": "55555555-5555-4555-8555-555555555555",
          "qty": "6.000",
          "created_at": "2026-12-21T11:00:00Z",
          "updated_at": "2026-12-21T11:00:00Z"
        }
      ],
      "created_at": "2026-12-21T11:00:00Z",
      "updated_at": "2026-12-21T11:00:00Z"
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

## Get transfer by ID

`GET /api/v1/stock/transfers/{transfer_id}` — returns a transfer and its item lines.

Sample request:

```http
GET /api/v1/stock/transfers/eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

Response (HTTP 200):

```json
{
  "success": true,
  "message": "Transfer retrieved",
  "data": {
    "id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
    "company_id": "11111111-1111-4111-8111-111111111111",
    "transfer_number": "TRS-26-27-001",
    "no_of_items": 1,
    "status": "DRAFT",
    "notes": "Move stock to the retail store",
    "items": [
      {
        "id": "ffffffff-ffff-4fff-8fff-ffffffffffff",
        "transfer_id": "eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee",
        "item_id": "33333333-3333-4333-8333-333333333333",
        "from_facility": "44444444-4444-4444-8444-444444444444",
        "to_facility": "55555555-5555-4555-8555-555555555555",
        "qty": "6.000",
        "created_at": "2026-12-21T11:00:00Z",
        "updated_at": "2026-12-21T11:00:00Z"
      }
    ],
    "created_at": "2026-12-21T11:00:00Z",
    "updated_at": "2026-12-21T11:00:00Z"
  },
  "error": null,
  "meta": null
}
```

## Related actions

- `PATCH /api/v1/stock/transfers/{transfer_id}` — edits a draft; supplying `items` replaces all lines.
- `POST /api/v1/stock/transfers/{transfer_id}/submit` — validates and moves stock between facilities atomically, then sets status to `SUBMITTED` and returns the updated transfer envelope. Rejects insufficient source stock with HTTP 409 and source/destination being the same facility with HTTP 422.

## Errors

Insufficient source stock (HTTP 409):

```json
{
  "success": false,
  "message": "Insufficient stock at the source facility",
  "data": null,
  "error": {"code": "HTTP_409", "details": []},
  "meta": null
}
```
