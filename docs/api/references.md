# References API

Base path: `/api/v1`

Requires login cookies. Access is restricted to the assigned sales executive, backup executives, directly listed superior roles, and the super-admin bypass, within the actor's accessible companies. No module-specific permission code is required beyond company access.

## List references

`GET /api/v1/references?company_id=<uuid>` — paginated visible references with customer and executive names.

Query parameters: `company_id` (required), `customer_id`, `sales_executive_id`, `status`, `stage`, `page`, `page_size`.

Sample request:

```http
GET /api/v1/references?company_id=f13a0471-9307-4fb5-bb73-d094981bad49&page=1&page_size=20
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

Response (HTTP 200):

```json
{
  "success": true,
  "message": "References retrieved",
  "data": [
    {
      "id": "dfed5e4d-ed61-4bad-917b-6fbb86a1423d",
      "ref_name": "RF-26-27-001",
      "company_id": "f13a0471-9307-4fb5-bb73-d094981bad49",
      "customer_id": "85a05e2e-46a2-48fa-af67-110d3472b86c",
      "customer_name": "Arkah Retail",
      "sales_executive_id": "02c10135-d49c-4c05-bcc9-749a87d4ca2d",
      "sales_executive_name": "Arun Kumar",
      "backup_executive_id": ["da2807b8-3b9f-4faa-8bef-70f4d61e1a31"],
      "backup_executive_names": ["Priya Ravi"],
      "is_credit": false,
      "mobile_no": null,
      "status": "active",
      "stage": "quotation"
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

## Get reference by ID

`GET /api/v1/references/{reference_id}` — returns reference details with linked enquiry and quotation summaries.

Sample request:

```http
GET /api/v1/references/dfed5e4d-ed61-4bad-917b-6fbb86a1423d
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

Response (HTTP 200):

```json
{
  "success": true,
  "message": "Reference retrieved",
  "data": {
    "id": "dfed5e4d-ed61-4bad-917b-6fbb86a1423d",
    "ref_name": "RF-26-27-001",
    "company_id": "f13a0471-9307-4fb5-bb73-d094981bad49",
    "customer_id": "85a05e2e-46a2-48fa-af67-110d3472b86c",
    "customer_name": "Arkah Retail",
    "sales_executive_id": "02c10135-d49c-4c05-bcc9-749a87d4ca2d",
    "sales_executive_name": "Arun Kumar",
    "backup_executive_id": ["da2807b8-3b9f-4faa-8bef-70f4d61e1a31"],
    "backup_executive_names": ["Priya Ravi"],
    "is_credit": false,
    "mobile_no": null,
    "status": "active",
    "stage": "quotation",
    "enquiries": [
      {
        "id": "94cbb6de-c180-4b0e-9c3d-c9696759a46a",
        "enquiry_no": "ENQ-26-27-001",
        "status": "submitted"
      }
    ],
    "quotations": [
      {
        "id": "35ab01da-57e3-4ae6-bf2f-cb218a1ab791",
        "quotation_no": "QTN-26-27-001",
        "status": "draft"
      }
    ]
  },
  "error": null,
  "meta": null
}
```

## Get enquiry by ID

`GET /api/v1/enquiries/{enquiry_id}` — returns the enquiry with paginated items including original extracted values and final quantities. Pagination metadata applies to the items array.

Sample request:

```http
GET /api/v1/enquiries/94cbb6de-c180-4b0e-9c3d-c9696759a46a?page=1&page_size=20
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

Response (HTTP 200):

```json
{
  "success": true,
  "message": "Enquiry retrieved",
  "data": {
    "id": "94cbb6de-c180-4b0e-9c3d-c9696759a46a",
    "enquiry_no": "ENQ-26-27-001",
    "company_id": "f13a0471-9307-4fb5-bb73-d094981bad49",
    "enquiry_date": "2026-12-19",
    "status": "draft",
    "reason": null,
    "customer_name": "Arkah Retail",
    "items": [
      {
        "id": "6a2365fe-3e5f-4d82-ad47-fb837ea6652d",
        "enquiry_id": "94cbb6de-c180-4b0e-9c3d-c9696759a46a",
        "item_name": "Copper cable 943a6",
        "extracted_item_name": null,
        "extracted_item_code": null,
        "extracted_qty": null,
        "qty": "10.000",
        "match_status": "manually_matched",
        "line_number": 1,
        "is_deleted": false
      },
      {
        "id": "216900d2-b9ae-477d-9167-85520b7be6f6",
        "enquiry_id": "94cbb6de-c180-4b0e-9c3d-c9696759a46a",
        "item_name": "Copper cable 943a6",
        "extracted_item_name": "Copper cable 943a6",
        "extracted_item_code": "CAB-48af1",
        "extracted_qty": "2.000",
        "qty": null,
        "match_status": "matched",
        "line_number": 2,
        "is_deleted": false
      }
    ]
  },
  "error": null,
  "meta": {
    "pagination": {
      "page": 1,
      "page_size": 20,
      "total_items": 2,
      "total_pages": 1,
      "has_next": false,
      "has_previous": false
    }
  }
}
```

## Get quotation by ID

`GET /api/v1/quotations/{quotation_id}` — returns the quotation with totals and paginated priced items. Pagination metadata applies to the items array.

Sample request:

```http
GET /api/v1/quotations/db49e6a9-9f0d-4d87-bed6-322a0a3d7cc8?page=1&page_size=20
Cookie: lt_access=<token>; lt_refresh=<token>; lt_csrf=<token>
```

Response (HTTP 200):

```json
{
  "success": true,
  "message": "Quotation retrieved",
  "data": {
    "id": "db49e6a9-9f0d-4d87-bed6-322a0a3d7cc8",
    "quotation_no": "QTN-26-27-002",
    "company_id": "f13a0471-9307-4fb5-bb73-d094981bad49",
    "ref_id": "0297f5cc-ec8f-4ce9-bff9-a758363a180d",
    "enquiry_id": null,
    "quotation_date": "2026-12-19",
    "status": "draft",
    "reason": null,
    "customer_name": "Arkah Retail",
    "subtotal": "1250.00",
    "discount_amount": "0.00",
    "taxable_amount": "1250.00",
    "tax_amount": "225.00",
    "order_value": "1475.00",
    "items": [
      {
        "id": "46123846-b5e4-4c30-a9d0-7fe3480f1b90",
        "quotation_id": "db49e6a9-9f0d-4d87-bed6-322a0a3d7cc8",
        "item_name": "Copper cable 943a6",
        "qty": "10.000",
        "price": "125.00",
        "line_number": 1,
        "amount": "1250.00",
        "gst_rate": "18.0000",
        "discount_amount": "0.00",
        "taxable_amount": "1250.00",
        "tax_amount": "225.00",
        "is_deleted": false
      }
    ]
  },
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

Inaccessible or missing record (HTTP 404):

```json
{
  "success": false,
  "message": "Resource not found",
  "data": null,
  "error": {"code": "HTTP_404", "details": []},
  "meta": null
}
```
