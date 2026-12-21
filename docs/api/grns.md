# GRN API

Base path: `/api/v1/stock/grns`

Permissions: `stock.view` for reads, `stock.manage` for writes. All routes require login cookies; POST/PATCH routes require `X-CSRF-Token`.

## Create GRN

`POST /api/v1/stock/grns?company_id=<uuid>` — creates a draft GRN. `idempotency` is required and unique per company. Repeating the same key and payload returns the existing GRN; reusing the key with a different payload returns HTTP 409.

Sample request:

```http
POST /api/v1/stock/grns?company_id=11111111-1111-4111-8111-111111111111
Content-Type: application/json
X-CSRF-Token: <csrf-token>
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

```json
{
  "idempotency": "web-req-923784",
  "supplier_id": "22222222-2222-4222-8222-222222222222",
  "grn_date": "2026-05-12",
  "invoice_value": 12500.00,
  "notes": "Morning delivery",
  "items": [
    {
      "item_id": "33333333-3333-4333-8333-333333333333",
      "price": 125.00,
      "qty": "20.000",
      "facility_breakdown": [
        {"facility_id": "44444444-4444-4444-8444-444444444444", "qty": "20.000"}
      ]
    }
  ]
}
```

Response (HTTP 201):

```json
{
  "success": true,
  "message": "GRN created",
  "data": {
    "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    "company_id": "11111111-1111-4111-8111-111111111111",
    "supplier_id": "22222222-2222-4222-8222-222222222222",
    "grn_date": "2026-05-12",
    "invoice_value": "12500.00",
    "no_of_items": 1,
    "status": "DRAFT",
    "idempotency": "web-req-923784",
    "cancel_reason": null,
    "notes": "Morning delivery",
    "items": [
      {
        "id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
        "grn_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        "item_id": "33333333-3333-4333-8333-333333333333",
        "price": "125.00",
        "qty": "20.000",
        "facility_breakdown": [
          {"facility_id": "44444444-4444-4444-8444-444444444444", "qty": "20.000"}
        ],
        "created_at": "2026-05-12T09:00:00Z",
        "updated_at": "2026-05-12T09:00:00Z"
      }
    ],
    "created_at": "2026-05-12T09:00:00Z",
    "updated_at": "2026-05-12T09:00:00Z"
  },
  "error": null,
  "meta": null
}
```

## List GRNs

`GET /api/v1/stock/grns?company_id=<uuid>` — paginated list. Optional query filters: `status` (`DRAFT`, `SUBMITTED`, `CANCELLED`), `supplier_id`, `date_from`, `date_to`, `page`, `page_size`.

Sample request:

```http
GET /api/v1/stock/grns?company_id=11111111-1111-4111-8111-111111111111&status=DRAFT&page=1&page_size=20
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

Response (HTTP 200):

```json
{
  "success": true,
  "message": "Resources retrieved successfully",
  "data": [
    {
      "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
      "company_id": "11111111-1111-4111-8111-111111111111",
      "supplier_id": "22222222-2222-4222-8222-222222222222",
      "grn_date": "2026-05-12",
      "invoice_value": "12500.00",
      "no_of_items": 1,
      "status": "DRAFT",
      "idempotency": "web-req-923784",
      "cancel_reason": null,
      "notes": "Morning delivery",
      "items": [
        {
          "id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
          "grn_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
          "item_id": "33333333-3333-4333-8333-333333333333",
          "price": "125.00",
          "qty": "20.000",
          "facility_breakdown": [
            {"facility_id": "44444444-4444-4444-8444-444444444444", "qty": "20.000"}
          ],
          "created_at": "2026-05-12T09:00:00Z",
          "updated_at": "2026-05-12T09:00:00Z"
        }
      ],
      "created_at": "2026-05-12T09:00:00Z",
      "updated_at": "2026-05-12T09:00:00Z"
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

## Get GRN by ID

`GET /api/v1/stock/grns/{grn_id}` — returns a GRN and its item lines.

Sample request:

```http
GET /api/v1/stock/grns/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

Response (HTTP 200):

```json
{
  "success": true,
  "message": "GRN retrieved",
  "data": {
    "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    "company_id": "11111111-1111-4111-8111-111111111111",
    "supplier_id": "22222222-2222-4222-8222-222222222222",
    "grn_date": "2026-05-12",
    "invoice_value": "12500.00",
    "no_of_items": 1,
    "status": "DRAFT",
    "idempotency": "web-req-923784",
    "cancel_reason": null,
    "notes": "Morning delivery",
    "items": [
      {
        "id": "bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb",
        "grn_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        "item_id": "33333333-3333-4333-8333-333333333333",
        "price": "125.00",
        "qty": "20.000",
        "facility_breakdown": [
          {"facility_id": "44444444-4444-4444-8444-444444444444", "qty": "20.000"}
        ],
        "created_at": "2026-05-12T09:00:00Z",
        "updated_at": "2026-05-12T09:00:00Z"
      }
    ],
    "created_at": "2026-05-12T09:00:00Z",
    "updated_at": "2026-05-12T09:00:00Z"
  },
  "error": null,
  "meta": null
}
```

## Patch GRN

`PATCH /api/v1/stock/grns/{grn_id}` — edits a draft. Supplying `items` replaces all item lines. Only draft GRNs can be edited.

Sample request:

```http
PATCH /api/v1/stock/grns/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa
Content-Type: application/json
X-CSRF-Token: <csrf-token>
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

```json
{
  "notes": "Corrected delivery note",
  "items": [
    {
      "item_id": "33333333-3333-4333-8333-333333333333",
      "price": 125.00,
      "qty": "20.000",
      "facility_breakdown": [
        {"facility_id": "44444444-4444-4444-8444-444444444444", "qty": "20.000"}
      ]
    }
  ]
}
```

Response (HTTP 200):

```json
{
  "success": true,
  "message": "GRN updated",
  "data": {
    "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    "company_id": "11111111-1111-4111-8111-111111111111",
    "supplier_id": "22222222-2222-4222-8222-222222222222",
    "grn_date": "2026-05-12",
    "invoice_value": "12500.00",
    "no_of_items": 1,
    "status": "DRAFT",
    "idempotency": "web-req-923784",
    "cancel_reason": null,
    "notes": "Corrected delivery note",
    "items": [
      {
        "id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
        "grn_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        "item_id": "33333333-3333-4333-8333-333333333333",
        "price": "125.00",
        "qty": "20.000",
        "facility_breakdown": [
          {"facility_id": "44444444-4444-4444-8444-444444444444", "qty": "20.000"}
        ],
        "created_at": "2026-05-12T09:10:00Z",
        "updated_at": "2026-05-12T09:10:00Z"
      }
    ],
    "created_at": "2026-05-12T09:00:00Z",
    "updated_at": "2026-05-12T09:10:00Z"
  },
  "error": null,
  "meta": null
}
```

## Submit GRN

`POST /api/v1/stock/grns/{grn_id}/submit` — no request body. Validates supplier, date, items, quantities, and facility allocations, then posts stock movements and increases inventory atomically. Response is the updated GRN with `status: "SUBMITTED"`.

```http
POST /api/v1/stock/grns/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/submit
X-CSRF-Token: <csrf-token>
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

```json
{
  "success": true,
  "message": "GRN submitted",
  "data": {
    "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    "status": "SUBMITTED",
    "no_of_items": 1,
    "items": [
      {
        "id": "cccccccc-cccc-4ccc-8ccc-cccccccccccc",
        "grn_id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
        "item_id": "33333333-3333-4333-8333-333333333333",
        "price": "125.00",
        "qty": "20.000",
        "facility_breakdown": [
          {"facility_id": "44444444-4444-4444-8444-444444444444", "qty": "20.000"}
        ],
        "created_at": "2026-05-12T09:10:00Z",
        "updated_at": "2026-05-12T09:10:00Z"
      }
    ],
    "company_id": "11111111-1111-4111-8111-111111111111",
    "supplier_id": "22222222-2222-4222-8222-222222222222",
    "grn_date": "2026-05-12",
    "invoice_value": "12500.00",
    "idempotency": "web-req-923784",
    "cancel_reason": null,
    "notes": "Corrected delivery note",
    "created_at": "2026-05-12T09:00:00Z",
    "updated_at": "2026-05-12T09:10:00Z"
  },
  "error": null,
  "meta": null
}
```

## Cancel GRN

`POST /api/v1/stock/grns/{grn_id}/cancel` — cancels a draft. Submitted GRNs cannot be cancelled (HTTP 409).

Sample request:

```http
POST /api/v1/stock/grns/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa/cancel
Content-Type: application/json
X-CSRF-Token: <csrf-token>
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

```json
{
  "reason": "Created in error"
}
```

Response (HTTP 200):

```json
{
  "success": true,
  "message": "GRN cancelled",
  "data": {
    "id": "aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa",
    "company_id": "11111111-1111-4111-8111-111111111111",
    "supplier_id": "22222222-2222-4222-8222-222222222222",
    "grn_date": "2026-05-12",
    "invoice_value": "12500.00",
    "no_of_items": 1,
    "status": "CANCELLED",
    "idempotency": "web-req-923784",
    "cancel_reason": "Created in error",
    "notes": "Corrected delivery note",
    "items": [],
    "created_at": "2026-05-12T09:00:00Z",
    "updated_at": "2026-05-12T09:20:00Z"
  },
  "error": null,
  "meta": null
}
```

## Error examples

Validation error (HTTP 422):

```json
{
  "success": false,
  "message": "Validation failed",
  "data": null,
  "error": {
    "code": "VALIDATION_ERROR",
    "details": [
      {"field": "body.idempotency", "message": "Field required"}
    ]
  },
  "meta": null
}
```

Conflict (HTTP 409), for example editing a submitted GRN:

```json
{
  "success": false,
  "message": "Only draft GRNs can be edited",
  "data": null,
  "error": {"code": "HTTP_409", "details": []},
  "meta": null
}
```
