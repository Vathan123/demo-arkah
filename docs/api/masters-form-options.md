# Masters Form Options API

Endpoints for retrieving unique dropdown/filter values for **Customers** and **Items** within a company.

- **Base path:** `/api/v1`
- **Authentication:** Requires `lt_access` login cookie
- **Permissions:** Requires `masters.view` and access to the specified `company_id`

---

## 1. Customer Form Options

Returns sorted, distinct non-blank values from existing customers for the given company.

### Request

```http
GET /api/v1/masters/customers/form-options?company_id=026ccbca-f7dd-424b-b877-28be45d1daa2
```

```bash
curl -X GET "http://localhost:8000/api/v1/masters/customers/form-options?company_id=026ccbca-f7dd-424b-b877-28be45d1daa2" \
  -H "Cookie: lt_access=<access_token>"
```

#### Query Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `company_id` | UUID | Yes | Owning company ID |

### Sample Response (`200 OK`)

```json
{
  "success": true,
  "message": "Customer form options retrieved",
  "data": {
    "registration_types": [
      "registered",
      "unregistered"
    ],
    "statuses": [
      "active",
      "inactive"
    ],
    "states": [
      "Telangana"
    ]
  },
  "error": null,
  "meta": null
}
```

---

## 2. Item Form Options

Returns sorted, distinct non-blank values from existing items for the given company.

### Request

```http
GET /api/v1/masters/items/form-options?company_id=026ccbca-f7dd-424b-b877-28be45d1daa2
```

```bash
curl -X GET "http://localhost:8000/api/v1/masters/items/form-options?company_id=026ccbca-f7dd-424b-b877-28be45d1daa2" \
  -H "Cookie: lt_access=<access_token>"
```

#### Query Parameters

| Parameter | Type | Required | Description |
|---|---|---|---|
| `company_id` | UUID | Yes | Owning company ID |

### Sample Response (`200 OK`)

```json
{
  "success": true,
  "message": "Item form options retrieved",
  "data": {
    "taxabilities": [
      "taxable",
      "Taxable"
    ],
    "gsts": [
      "18%"
    ],
    "brands": [
      "ABB",
      "Anchor",
      "Bajaj",
      "Comet",
      "Crompton",
      "Custom",
      "Dowells",
      "Epcos",
      "Havells",
      "Indiana",
      "JMV",
      "KEI",
      "Legrand",
      "L&T",
      "N/A",
      "Philips",
      "PHILIPS",
      "Polycab",
      "Precision",
      "Rittal",
      "Schneider Electric",
      "Siemens",
      "Socomec"
    ],
    "categories": [
      "Cable Management",
      "Cable Terminations",
      "Circuit Protection",
      "Conduits & Fittings",
      "Distribution Boards",
      "Earthing & Lightning",
      "Electrical Services",
      "Enclosures",
      "Industrial Control",
      "Lighting",
      "Panels & Busbars",
      "Power Factor Correction",
      "Switches & Sockets",
      "Switchgear",
      "Switchgear Accessories",
      "Wires & Cables"
    ],
    "item_types": [
      "accessories",
      "product"
    ],
    "types_of_supply": [
      "goods",
      "service"
    ]
  },
  "error": null,
  "meta": null
}
```

---

## Error Responses

- **`401 Unauthorized`**: Missing or invalid `lt_access` cookie.
- **`403 Forbidden`**: Caller lacks `masters.view` permission or access to `company_id`.
- **`422 Unprocessable Entity`**: Missing or invalid `company_id` UUID.
