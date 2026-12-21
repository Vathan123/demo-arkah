# Stock Adjustments API

Base path: `/api/v1/stock/adjustments`

Permissions: `stock.view` for reads, `stock.manage` for creates. Requires login cookies; POST requires `X-CSRF-Token`.

## Create stock adjustment

`POST /api/v1/stock/adjustments?company_id=<uuid>` — applies a nonzero signed quantity change immediately. Positive values increase stock, negative values decrease it. Insufficient stock returns HTTP 409.

Sample request:

```http
POST /api/v1/stock/adjustments?company_id=11111111-1111-4111-8111-111111111111
Content-Type: application/json
X-CSRF-Token: <csrf-token>
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

```json
{
  "facility_id": "44444444-4444-4444-8444-444444444444",
  "item_id": "33333333-3333-4333-8333-333333333333",
  "qty_adjusted": "-2.000",
  "reason": "Damaged during handling",
  "notes": "Two units removed from saleable stock"
}
```

Response (HTTP 201):

```json
{
  "success": true,
  "message": "Stock adjustment created",
  "data": {
    "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
    "company_id": "11111111-1111-4111-8111-111111111111",
    "facility_id": "44444444-4444-4444-8444-444444444444",
    "adjustment_number": "ADJ-26-27-001",
    "item_id": "33333333-3333-4333-8333-333333333333",
    "qty_adjusted": "-2.000",
    "qty_before": "20.000",
    "qty_after": "18.000",
    "reason": "Damaged during handling",
    "notes": "Two units removed from saleable stock",
    "created_at": "2026-12-21T10:00:00Z",
    "updated_at": "2026-12-21T10:00:00Z"
  },
  "error": null,
  "meta": null
}
```

## List stock adjustments

`GET /api/v1/stock/adjustments?company_id=<uuid>` — paginated list. Optional filters: `facility_id`, `item_id`, `page`, `page_size`.

Sample request:

```http
GET /api/v1/stock/adjustments?company_id=11111111-1111-4111-8111-111111111111&page=1&page_size=20
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

Response (HTTP 200):

```json
{
  "success": true,
  "message": "Resources retrieved successfully",
  "data": [
    {
      "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
      "company_id": "11111111-1111-4111-8111-111111111111",
      "facility_id": "44444444-4444-4444-8444-444444444444",
      "adjustment_number": "ADJ-26-27-001",
      "item_id": "33333333-3333-4333-8333-333333333333",
      "qty_adjusted": "-2.000",
      "qty_before": "20.000",
      "qty_after": "18.000",
      "reason": "Damaged during handling",
      "notes": "Two units removed from saleable stock",
      "created_at": "2026-12-21T10:00:00Z",
      "updated_at": "2026-12-21T10:00:00Z"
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

## Get stock adjustment by ID

`GET /api/v1/stock/adjustments/{adjustment_id}` — returns one adjustment.

Sample request:

```http
GET /api/v1/stock/adjustments/dddddddd-dddd-4ddd-8ddd-dddddddddddd
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

Response (HTTP 200):

```json
{
  "success": true,
  "message": "Stock adjustment retrieved",
  "data": {
    "id": "dddddddd-dddd-4ddd-8ddd-dddddddddddd",
    "company_id": "11111111-1111-4111-8111-111111111111",
    "facility_id": "44444444-4444-4444-8444-444444444444",
    "adjustment_number": "ADJ-26-27-001",
    "item_id": "33333333-3333-4333-8333-333333333333",
    "qty_adjusted": "-2.000",
    "qty_before": "20.000",
    "qty_after": "18.000",
    "reason": "Damaged during handling",
    "notes": "Two units removed from saleable stock",
    "created_at": "2026-12-21T10:00:00Z",
    "updated_at": "2026-12-21T10:00:00Z"
  },
  "error": null,
  "meta": null
}
```

## Errors

Zero quantity (HTTP 422):

```json
{
  "success": false,
  "message": "Validation failed",
  "data": null,
  "error": {
    "code": "VALIDATION_ERROR",
    "details": [
      {"field": "body.qty_adjusted", "message": "Quantity change must not be zero"}
    ]
  },
  "meta": null
}
```

Insufficient stock (HTTP 409):

```json
{
  "success": false,
  "message": "Insufficient stock at the source facility",
  "data": null,
  "error": {"code": "HTTP_409", "details": []},
  "meta": null
}
```
