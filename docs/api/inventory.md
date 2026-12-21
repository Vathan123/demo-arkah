# Inventory API

Base path: `/api/v1/stock/inventory`

Permission: `stock.view`. Requires login cookies.

## Get inventory

`GET /api/v1/stock/inventory?company_id=<uuid>` — returns one row per item with balances grouped across all facilities.

Query parameters:

| Name | Type | Required | Description |
| --- | --- | --- | --- |
| `company_id` | UUID | yes | Company scope |
| `facility_id` | UUID | no | Restrict items and balances to one facility |
| `item_id` | UUID | no | Filter a single item |
| `sku_code` | string | no | Case-insensitive contains match on item code (`item_code`) |
| `search` | string | no | Case-insensitive contains match on item name |
| `page` | int | no | Page number, default 1 |
| `page_size` | int | no | Page size 1-100, default 20 |

Sample request:

```http
GET /api/v1/stock/inventory?company_id=11111111-1111-4111-8111-111111111111&page=1&page_size=20
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

Response (HTTP 200):

```json
{
  "success": true,
  "message": "Resources retrieved successfully",
  "data": [
    {
      "item_id": "33333333-3333-4333-8333-333333333333",
      "item_name": "Steel Bolt",
      "sku_code": "BOLT-001",
      "total_on_hand": "26.000",
      "facilities": [
        {
          "facility_id": "44444444-4444-4444-8444-444444444444",
          "facility_name": "Warehouse",
          "on_hand": "20.000"
        },
        {
          "facility_id": "55555555-5555-4555-8555-555555555555",
          "facility_name": "Store",
          "on_hand": "6.000"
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

Sample request filtered by SKU code:

```http
GET /api/v1/stock/inventory?company_id=11111111-1111-4111-8111-111111111111&sku_code=BOLT-001
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

Sample request searched by item name:

```http
GET /api/v1/stock/inventory?company_id=11111111-1111-4111-8111-111111111111&search=bolt
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

Sample request restricted to one facility (only that facility appears in `facilities`):

```http
GET /api/v1/stock/inventory?company_id=11111111-1111-4111-8111-111111111111&facility_id=44444444-4444-4444-8444-444444444444
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

```json
{
  "success": true,
  "message": "Resources retrieved successfully",
  "data": [
    {
      "item_id": "33333333-3333-4333-8333-333333333333",
      "item_name": "Steel Bolt",
      "sku_code": "BOLT-001",
      "total_on_hand": "20.000",
      "facilities": [
        {
          "facility_id": "44444444-4444-4444-8444-444444444444",
          "facility_name": "Warehouse",
          "on_hand": "20.000"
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

## Errors

Company not accessible or missing (HTTP 404):

```json
{
  "success": false,
  "message": "Company not found",
  "data": null,
  "error": {"code": "HTTP_404", "details": []},
  "meta": null
}
```
