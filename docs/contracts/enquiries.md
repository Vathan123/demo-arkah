# Enquiry, extraction, reference and quotation API contract

Implemented in code with migrations `014_enquiries_and_quotations` and `015_quotation_splits`. Apply the migrations explicitly before using these endpoints. The examples below were generated through FastAPI against a disposable PostgreSQL database; Supabase/Gemini calls were simulated. IDs are illustrative. No production credentials are shown.

## Shared contract

Base path `/api/v1`. Send the existing authenticated session cookies and CSRF header on writes as described in [common conventions](common.md). Top-level creates and lists require a UUID `company_id` query parameter; record/nested routes derive company ownership from the stored document. No new module permissions are required. Access is restricted to the assigned executive, backup executives, directly listed superior roles and the existing super-admin bypass, within the actor's accessible companies.

POST enquiry and direct quotation automatically create their reference and nested item rows in one transaction. Do not send a reference ID, generated numbers or audit actor IDs. Customer, sales executive and document date are required; draft items may be empty. Requests use master IDs; response items show item names while retaining line IDs for PATCH. Executive names accompany executive IDs. Audit fields remain stored but are omitted from responses.

Collection lists use `page` (default 1) and `page_size` (default 20, maximum 100). GET enquiry/quotation by ID includes `data.items`; its pagination metadata applies to those items. An out-of-range page still returns the header with `items:[]`. There is no separate enquiry items GET/POST and no quotation items POST. The quotation items GET is retained.

PATCH item rows with an `id` update existing lines; rows without `id` are added. Omitted rows remain unchanged. Explicit `is_deleted:true` soft-deletes an identified line. A line must belong to the document. Enquiry PATCH supports `enquiry_date` and `items`; quotation PATCH supports `quotation_date`, `discount_amount` and `items`. Extracted name/code/quantity cannot be overwritten by manual PATCH.

Quotation item `splits` are optional. Each split has a client supplied `split_key` (unique within its item) and positive `qty`. When splits are present, their quantities must add up exactly to the quotation item's `qty`. POST accepts splits inside each item. On PATCH, omitting `splits` keeps that item's current splits; supplying `splits` replaces its full split list; `splits: []` clears it. Updating an item quantity must preserve the quantity rule for existing splits. Split changes are allowed only while the quotation is a draft. Quotation POST, PATCH, GET by ID, and quotation items GET return a `splits` array for each item, including `[]` when there are none.

Example quotation item request:

```json
{
  "item_id": "<item-uuid>",
  "qty": "5.000",
  "price": "100.00",
  "splits": [
    {"split_key": "warehouse", "qty": "2.000"},
    {"split_key": "store", "qty": "3.000"}
  ]
}
```

Example item in a response (existing price/tax fields also remain):

```json
{
  "id": "<quotation-item-uuid>",
  "quotation_id": "<quotation-uuid>",
  "item_name": "Copper cable",
  "qty": "5.000",
  "price": "100.00",
  "splits": [
    {"id": "<split-uuid-1>", "quotation_item_id": "<quotation-item-uuid>", "split_key": "warehouse", "qty": "2.000"},
    {"id": "<split-uuid-2>", "quotation_item_id": "<quotation-item-uuid>", "split_key": "store", "qty": "3.000"}
  ]
}
```

Only drafts may be edited or cancelled. Cancellation requires a reason. Pending/processing extraction blocks enquiry submission and cancellation. Enquiry submission requires at least one active matched item with a positive user-entered final quantity; it generates a draft quotation with zero prices on the same reference. Submitted documents cannot be edited or cancelled.

Quotation discount is a whole-document currency amount applied before GST. Distribute it proportionally across line amounts, carrying cent rounding forward to the final applicable line; calculate GST per discounted line using the current master numeric GST percentage. Currency uses Decimal ROUND_HALF_UP to two decimals. Discount cannot exceed subtotal. Missing/invalid draft GST has null rate and zero provisional tax; submission requires valid numeric GST, customer `type=customer` and items `type=main`. Submitted totals/rates are retained as snapshots. RF/ENQ/QTN sequences reset per company each April in Asia/Kolkata.

Uploads accept multiple `files`, maximum 15 MiB each: JPEG/PNG/WebP, PDF, .xlsx/.xls, UTF-8 text and CSV. Store one extraction per file in the configured public Supabase bucket and return an array with HTTP 202. The separate worker processes files in upload order for each enquiry, appending enquiry line numbers. An earlier failed file holds later files until manually retried. Three attempts per cycle; manual retry grants another three while preserving lifetime attempts. Sources remain in the bucket until explicitly removed.

The worker maps `sku_name` to `extracted_item_name`, `sku_code` to `extracted_item_code`, and `qty` to `extracted_qty`. It tries exact case-sensitive item code first, then name, within the company. If no separate code exists it also tries the extracted name as a code. Ambiguous names remain unmatched. Final `qty` stays null until manually entered. Completion writes item rows and completed status atomically. Source rows and worker lease tokens prevent duplicate results on retries/restarts.


## Create enquiry

Create the reference, draft enquiry and supplied items atomically.

```http
POST /api/v1/enquiries?company_id=f13a0471-9307-4fb5-bb73-d094981bad49
Content-Type: application/json
```

Sample request body:

```json
{
  "customer_id": "85a05e2e-46a2-48fa-af67-110d3472b86c",
  "sales_executive_id": "02c10135-d49c-4c05-bcc9-749a87d4ca2d",
  "backup_executive_id": [
    "da2807b8-3b9f-4faa-8bef-70f4d61e1a31"
  ],
  "enquiry_date": "2026-12-19",
  "items": [
    {
      "item_id": "f4a92786-c268-4f87-9b2d-934e5f07f30d",
      "qty": "10.000"
    }
  ]
}
```

Response: HTTP 201

```json
{
  "success": true,
  "message": "Enquiry created",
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
      }
    ],
    "ref_id": "dfed5e4d-ed61-4bad-917b-6fbb86a1423d",
    "ref_name": "RF-26-27-001"
  },
  "error": null,
  "meta": null
}
```

## Upload requirements

Derive company from the enquiry. Upload files, persist pending jobs, then return before Gemini runs. Multipart request (the client supplies the boundary):

```sh
curl -X POST "https://api.example.com/api/v1/enquiries/94cbb6de-c180-4b0e-9c3d-c9696759a46a/extractions" -b cookies.txt -H "X-CSRF-Token: <session-csrf-token>" -F "files=@requirements.txt;type=text/plain"
```

Response: HTTP 202

```json
{
  "success": true,
  "message": "Extractions queued",
  "data": [
    {
      "id": "dd57fbff-23ac-4426-9f7c-36f5fe80605f",
      "enquiry_id": "94cbb6de-c180-4b0e-9c3d-c9696759a46a",
      "company_id": "f13a0471-9307-4fb5-bb73-d094981bad49",
      "status": "pending",
      "files": [
        {
          "filename": "requirements.txt",
          "content_type": "text/plain",
          "url": "https://example.supabase.co/storage/v1/object/public/documents/requirements.txt"
        }
      ],
      "attempt_count": 0,
      "last_error": null
    }
  ],
  "error": null,
  "meta": null
}
```

## Retry failed extraction

A failed extraction returns to pending. Keep lifetime attempts; grant three new attempts. Only a draft enquiry permits retry.

```http
POST /api/v1/extractions/dd57fbff-23ac-4426-9f7c-36f5fe80605f/retry
```

Request body: none.

Response: HTTP 202

```json
{
  "success": true,
  "message": "Extraction queued for retry",
  "data": {
    "id": "dd57fbff-23ac-4426-9f7c-36f5fe80605f",
    "enquiry_id": "94cbb6de-c180-4b0e-9c3d-c9696759a46a",
    "company_id": "f13a0471-9307-4fb5-bb73-d094981bad49",
    "status": "pending",
    "files": [
      {
        "filename": "requirements.txt",
        "content_type": "text/plain",
        "url": "https://example.supabase.co/storage/v1/object/public/documents/requirements.txt"
      }
    ],
    "attempt_count": 3,
    "last_error": "Document extraction failed; retry after checking the file and service configuration"
  },
  "error": null,
  "meta": null
}
```

## List enquiry extractions

Return extraction metadata/status in upload order.

```http
GET /api/v1/enquiries/94cbb6de-c180-4b0e-9c3d-c9696759a46a/extractions?page=1&page_size=20
```

Request body: none.

Response: HTTP 200

```json
{
  "success": true,
  "message": "Extractions retrieved",
  "data": [
    {
      "id": "dd57fbff-23ac-4426-9f7c-36f5fe80605f",
      "enquiry_id": "94cbb6de-c180-4b0e-9c3d-c9696759a46a",
      "company_id": "f13a0471-9307-4fb5-bb73-d094981bad49",
      "status": "completed",
      "files": [
        {
          "filename": "requirements.txt",
          "content_type": "text/plain",
          "url": "https://example.supabase.co/storage/v1/object/public/documents/requirements.txt"
        }
      ],
      "attempt_count": 4,
      "last_error": null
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

## Get extraction progress

Return status and upload metadata. Read extracted item results through enquiry GET by ID.

```http
GET /api/v1/extractions/dd57fbff-23ac-4426-9f7c-36f5fe80605f
```

Request body: none.

Response: HTTP 200

```json
{
  "success": true,
  "message": "Extraction retrieved",
  "data": {
    "id": "dd57fbff-23ac-4426-9f7c-36f5fe80605f",
    "enquiry_id": "94cbb6de-c180-4b0e-9c3d-c9696759a46a",
    "company_id": "f13a0471-9307-4fb5-bb73-d094981bad49",
    "status": "completed",
    "files": [
      {
        "filename": "requirements.txt",
        "content_type": "text/plain",
        "url": "https://example.supabase.co/storage/v1/object/public/documents/requirements.txt"
      }
    ],
    "attempt_count": 4,
    "last_error": null
  },
  "error": null,
  "meta": null
}
```

## List enquiries

Include customer_name and backend no_of_items (active row count). Optional filters: ref_id, status, date_from, date_to.

```http
GET /api/v1/enquiries?company_id=f13a0471-9307-4fb5-bb73-d094981bad49&page=1&page_size=20
```

Request body: none.

Response: HTTP 200

```json
{
  "success": true,
  "message": "Documents retrieved",
  "data": [
    {
      "id": "94cbb6de-c180-4b0e-9c3d-c9696759a46a",
      "enquiry_no": "ENQ-26-27-001",
      "company_id": "f13a0471-9307-4fb5-bb73-d094981bad49",
      "ref_id": "dfed5e4d-ed61-4bad-917b-6fbb86a1423d",
      "ref_name": "RF-26-27-001",
      "enquiry_date": "2026-12-19",
      "status": "draft",
      "reason": null,
      "customer_name": "Arkah Retail",
      "no_of_items": 2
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

## Get enquiry with items

Include customer_name and paginated items, with original extracted values and separate final qty. Omit reference details and audit fields.

```http
GET /api/v1/enquiries/94cbb6de-c180-4b0e-9c3d-c9696759a46a?page=1&page_size=20
```

Request body: none.

Response: HTTP 200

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

## Update enquiry and items

Update an existing line by its line UUID. Rows without id add new lines; omitted lines are unchanged.

```http
PATCH /api/v1/enquiries/94cbb6de-c180-4b0e-9c3d-c9696759a46a
Content-Type: application/json
```

Sample request body:

```json
{
  "items": [
    {
      "id": "216900d2-b9ae-477d-9167-85520b7be6f6",
      "qty": "2.000"
    }
  ]
}
```

Response: HTTP 200

```json
{
  "success": true,
  "message": "Enquiry updated",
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
        "qty": "2.000",
        "match_status": "matched",
        "line_number": 2,
        "is_deleted": false
      }
    ]
  },
  "error": null,
  "meta": null
}
```

## Submit enquiry

Validate final lines, submit, and automatically create a zero-price draft quotation on the existing reference. Return generated quotation identifiers.

```http
PATCH /api/v1/enquiries/94cbb6de-c180-4b0e-9c3d-c9696759a46a/submit
```

Request body: none.

Response: HTTP 200

```json
{
  "success": true,
  "message": "Enquiry submitted; draft quotation created",
  "data": {
    "id": "94cbb6de-c180-4b0e-9c3d-c9696759a46a",
    "company_id": "f13a0471-9307-4fb5-bb73-d094981bad49",
    "enquiry_no": "ENQ-26-27-001",
    "ref_id": "dfed5e4d-ed61-4bad-917b-6fbb86a1423d",
    "ref_name": "RF-26-27-001",
    "customer_name": "Arkah Retail",
    "enquiry_date": "2026-12-19",
    "status": "submitted",
    "reason": null,
    "no_of_items": 2,
    "quotation_id": "35ab01da-57e3-4ae6-bf2f-cb218a1ab791",
    "quotation_no": "QTN-26-27-001"
  },
  "error": null,
  "meta": null
}
```

## List references

Return only visible references with customer_name and executive names. Optional filters: customer_id, sales_executive_id, status, stage.

```http
GET /api/v1/references?company_id=f13a0471-9307-4fb5-bb73-d094981bad49&page=1&page_size=20
```

Request body: none.

Response: HTTP 200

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
      "backup_executive_id": [
        "da2807b8-3b9f-4faa-8bef-70f4d61e1a31"
      ],
      "backup_executive_names": [
        "Priya Ravi"
      ],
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

## Get reference

Include reference/company/mobile/stage/status and linked document UUIDs, numbers and statuses. Apply executive/backup/direct-superior visibility.

```http
GET /api/v1/references/dfed5e4d-ed61-4bad-917b-6fbb86a1423d
```

Request body: none.

Response: HTTP 200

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
    "backup_executive_id": [
      "da2807b8-3b9f-4faa-8bef-70f4d61e1a31"
    ],
    "backup_executive_names": [
      "Priya Ravi"
    ],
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

## Create direct quotation

Automatically create a new reference and draft quotation with supplied items.

```http
POST /api/v1/quotations?company_id=f13a0471-9307-4fb5-bb73-d094981bad49
Content-Type: application/json
```

Sample request body:

```json
{
  "customer_id": "85a05e2e-46a2-48fa-af67-110d3472b86c",
  "sales_executive_id": "02c10135-d49c-4c05-bcc9-749a87d4ca2d",
  "backup_executive_id": [
    "da2807b8-3b9f-4faa-8bef-70f4d61e1a31"
  ],
  "quotation_date": "2026-12-19",
  "items": [
    {
      "item_id": "f4a92786-c268-4f87-9b2d-934e5f07f30d",
      "qty": "10.000",
      "price": "125.00"
    }
  ]
}
```

Response: HTTP 201

```json
{
  "success": true,
  "message": "Quotation created",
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
    "discount_amount": "0",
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
        "is_deleted": false,
        "splits": []
      }
    ],
    "ref_name": "RF-26-27-002"
  },
  "error": null,
  "meta": null
}
```

## List quotations

Return quotation headers and totals. Optional filters: ref_id, enquiry_id, status, date_from, date_to.

```http
GET /api/v1/quotations?company_id=f13a0471-9307-4fb5-bb73-d094981bad49&page=1&page_size=20
```

Request body: none.

Response: HTTP 200

```json
{
  "success": true,
  "message": "Documents retrieved",
  "data": [
    {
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
      "order_value": "1475.00"
    },
    {
      "id": "35ab01da-57e3-4ae6-bf2f-cb218a1ab791",
      "quotation_no": "QTN-26-27-001",
      "company_id": "f13a0471-9307-4fb5-bb73-d094981bad49",
      "ref_id": "dfed5e4d-ed61-4bad-917b-6fbb86a1423d",
      "enquiry_id": "94cbb6de-c180-4b0e-9c3d-c9696759a46a",
      "quotation_date": "2026-12-20",
      "status": "draft",
      "reason": null,
      "customer_name": "Arkah Retail",
      "subtotal": "0.00",
      "discount_amount": "0.00",
      "taxable_amount": "0.00",
      "tax_amount": "0.00",
      "order_value": "0.00"
    }
  ],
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

## Get quotation with items

Include customer_name, totals and paginated items with prices and calculated details. No audit fields or ref_name.

```http
GET /api/v1/quotations/db49e6a9-9f0d-4d87-bed6-322a0a3d7cc8?page=1&page_size=20
```

Request body: none.

Response: HTTP 200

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
        "is_deleted": false,
        "splits": []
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

## Update quotation and discount

Update line prices and apply a whole-quotation amount discount before GST. Omitted lines remain unchanged.

```http
PATCH /api/v1/quotations/db49e6a9-9f0d-4d87-bed6-322a0a3d7cc8
Content-Type: application/json
```

Sample request body:

```json
{
  "discount_amount": "100.00",
  "items": [
    {
      "id": "46123846-b5e4-4c30-a9d0-7fe3480f1b90",
      "price": "100.00"
    }
  ]
}
```

Response: HTTP 200

```json
{
  "success": true,
  "message": "Quotation updated",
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
    "subtotal": "1000.00",
    "discount_amount": "100.00",
    "taxable_amount": "900.00",
    "tax_amount": "162.00",
    "order_value": "1062.00",
    "items": [
      {
        "id": "46123846-b5e4-4c30-a9d0-7fe3480f1b90",
        "quotation_id": "db49e6a9-9f0d-4d87-bed6-322a0a3d7cc8",
        "item_name": "Copper cable 943a6",
        "qty": "10.000",
        "price": "100.00",
        "line_number": 1,
        "amount": "1000.00",
        "gst_rate": "18.0000",
        "discount_amount": "100.00",
        "taxable_amount": "900.00",
        "tax_amount": "162.00",
        "is_deleted": false,
        "splits": []
      }
    ]
  },
  "error": null,
  "meta": null
}
```

## List quotation items

Retained endpoint; return active item lines and shared pagination.

```http
GET /api/v1/quotations/db49e6a9-9f0d-4d87-bed6-322a0a3d7cc8/items?page=1&page_size=20
```

Request body: none.

Response: HTTP 200

```json
{
  "success": true,
  "message": "Quotation items retrieved",
  "data": [
    {
      "id": "46123846-b5e4-4c30-a9d0-7fe3480f1b90",
      "quotation_id": "db49e6a9-9f0d-4d87-bed6-322a0a3d7cc8",
      "item_name": "Copper cable 943a6",
      "qty": "10.000",
      "price": "100.00",
      "line_number": 1,
      "amount": "1000.00",
      "gst_rate": "18.0000",
      "discount_amount": "100.00",
      "taxable_amount": "900.00",
      "tax_amount": "162.00",
      "is_deleted": false,
      "splits": []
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

## Submit quotation

Require promoted customer, main items and valid GST. Lock against future edits/cancellation.

```http
PATCH /api/v1/quotations/db49e6a9-9f0d-4d87-bed6-322a0a3d7cc8/submit
```

Request body: none.

Response: HTTP 200

```json
{
  "success": true,
  "message": "Quotation submitted",
  "data": {
    "id": "db49e6a9-9f0d-4d87-bed6-322a0a3d7cc8",
    "quotation_no": "QTN-26-27-002",
    "company_id": "f13a0471-9307-4fb5-bb73-d094981bad49",
    "ref_id": "0297f5cc-ec8f-4ce9-bff9-a758363a180d",
    "enquiry_id": null,
    "quotation_date": "2026-12-19",
    "status": "submitted",
    "reason": null,
    "customer_name": "Arkah Retail",
    "subtotal": "1000.00",
    "discount_amount": "100.00",
    "taxable_amount": "900.00",
    "tax_amount": "162.00",
    "order_value": "1062.00"
  },
  "error": null,
  "meta": null
}
```

## Cancel draft enquiry

Only drafts with no pending/processing extraction can be cancelled.

```http
PATCH /api/v1/enquiries/b6379d9a-daf0-4414-bfe2-39682471c1b8/cancel
Content-Type: application/json
```

Sample request body:

```json
{
  "reason": "Customer withdrew the request."
}
```

Response: HTTP 200

```json
{
  "success": true,
  "message": "Enquiry cancelled",
  "data": {
    "id": "b6379d9a-daf0-4414-bfe2-39682471c1b8",
    "enquiry_no": "ENQ-26-27-002",
    "company_id": "f13a0471-9307-4fb5-bb73-d094981bad49",
    "enquiry_date": "2026-12-19",
    "status": "cancelled",
    "reason": "Customer withdrew the request.",
    "customer_name": "Arkah Retail",
    "items": []
  },
  "error": null,
  "meta": null
}
```

## Cancel draft quotation

Only drafts can be cancelled.

```http
PATCH /api/v1/quotations/f2203158-a1fe-464d-bf63-a818044dd05a/cancel
Content-Type: application/json
```

Sample request body:

```json
{
  "reason": "Customer declined the quotation."
}
```

Response: HTTP 200

```json
{
  "success": true,
  "message": "Quotation cancelled",
  "data": {
    "id": "f2203158-a1fe-464d-bf63-a818044dd05a",
    "quotation_no": "QTN-26-27-003",
    "company_id": "f13a0471-9307-4fb5-bb73-d094981bad49",
    "ref_id": "a574151d-b7b3-4689-9a80-0af8cd18f798",
    "enquiry_id": null,
    "quotation_date": "2026-12-19",
    "status": "cancelled",
    "reason": "Customer declined the quotation.",
    "customer_name": "Arkah Retail",
    "subtotal": "0.00",
    "discount_amount": "0.00",
    "taxable_amount": "0.00",
    "tax_amount": "0.00",
    "order_value": "0.00"
  },
  "error": null,
  "meta": null
}
```

## Error examples

Validation uses HTTP 422 and the shared VALIDATION_ERROR envelope. Missing/malformed company selectors, invalid lines, lead customers or temporary quotation items produce validation errors. Example:

```json
{
  "success": false,
  "message": "Validation failed",
  "data": null,
  "error": {
    "code": "VALIDATION_ERROR",
    "details": [
      {
        "field": "body.customer_id",
        "message": "Promote the lead to a customer before submitting"
      }
    ]
  },
  "meta": null
}
```

HTTP 409 is returned for locked documents, invalid retry states, or pending/processing extraction blocking an action. Example:

```json
{
  "success": false,
  "message": "Wait for pending/processing extraction to finish",
  "data": null,
  "error": {
    "code": "HTTP_409",
    "details": []
  },
  "meta": null
}
```

Unauthenticated requests use 401; inaccessible/missing company or document uses 404; invalid CSRF uses 403; storage failure uses 502 or 503. Worker/provider failures are persisted on the extraction job and do not change the earlier HTTP 202 upload response. Revision history and standalone manual matching/item endpoints are outside this release.
