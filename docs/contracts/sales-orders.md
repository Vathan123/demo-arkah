# Proposed Sales Order API contract

**Planning document only. These routes are not implemented.** It describes every endpoint in [the implementation plan](../../../SALES_ORDER_IMPLEMENTATION_PLAN.md) with a sample request and response. Field names and operations below are proposed for review; the open decisions at the end must be settled before their phase is coded. The [database schema](../../../SALES_ORDER_DATABASE_SCHEMA.md) defines stored fields.

## Shared rules and example IDs

- Base URL: `/api/v1`. All calls require the login cookies; write calls also require `X-CSRF-Token` copied from the readable `lt_csrf` cookie. Examples omit headers. No token or actor ID is sent in a body.
- Company-scoped **top-level create and list** routes require `?company_id=<uuid>`. Routes under a Sales Order UUID and by-ID routes derive the company from the stored record. No redundant company ID in their body. The backend checks company access and document visibility. No new Sales Order permission code is assumed here; access policy still needs agreement.
- Every success has `success`, `message`, `data`, `error`, `meta`. List responses include the same `meta.pagination` fields as all existing lists. Decimal quantities and money appear as strings, and IDs are UUIDs. The compact sample data objects below show the fields relevant to each operation; the final Pydantic read schemas will fix the complete field set before implementation.
- Example IDs: company `11111111-1111-4111-8111-111111111111`; customer `22222222-2222-4222-8222-222222222222`; executive `33333333-3333-4333-8333-333333333333`; item `44444444-4444-4444-8444-444444444444`; facility `55555555-5555-4555-8555-555555555555`; reference `66666666-6666-4666-8666-666666666666`; quotation `77777777-7777-4777-8777-777777777777`; order `88888888-8888-4888-8888-888888888888`; order line `99999999-9999-4999-8999-999999999999`. Other IDs are illustrative.
- A repeated `request_key` with the same canonical payload returns the original result; a reused key with different data returns HTTP 409. Quotation submission uses its unique quotation ID as the retry key. A request is atomic: no partial document, ledger or stock result.

## 1. Quotation handoff and Sales Orders

### 1. Submit quotation and create its Sales Order

`POST /api/v1/quotations/77777777-7777-4777-8777-777777777777/submit`  
Request body: none.

```json
{"success":true,"message":"Quotation submitted and Sales Order created","data":{"quotation_id":"77777777-7777-4777-8777-777777777777","quotation_status":"submitted","sales_order_id":"88888888-8888-4888-8888-888888888888","sales_order_status":"OPEN","ref_id":"66666666-6666-4666-8666-666666666666"},"error":null,"meta":null}
```

Validates the customer and active main items, applies GST-inclusive pricing, and commits quotation + order together. A permitted replay returns the same order ID. No stock movement.

### 2. Create a direct Sales Order

`POST /api/v1/sales-orders?company_id=11111111-1111-4111-8111-111111111111`

```json
{"request_key":"direct-so-2026-001","customer_id":"22222222-2222-4222-8222-222222222222","sales_executive_id":"33333333-3333-4333-8333-333333333333","so_date":"2026-12-18","items":[{"item_id":"44444444-4444-4444-8444-444444444444","qty":"2.000","price":"100.00"}]}
```

HTTP 201:

```json
{"success":true,"message":"Sales Order created","data":{"id":"88888888-8888-4888-8888-888888888888","company_id":"11111111-1111-4111-8111-111111111111","ref_id":"66666666-6666-4666-8666-666666666666","quotation_id":null,"so_number":"SO-26-27-001","status":"OPEN","order_value":"200.00","billable_amount":"200.00","items":[{"id":"99999999-9999-4999-8999-999999999999","item_id":"44444444-4444-4444-8444-444444444444","qty":"2.000","price":"100.00","amount":"200.00"}]},"error":null,"meta":null}
```

Creates the Reference and order together. `price` includes GST; there is no discount input. Number format is illustrative until confirmed.

### 3. List Sales Orders

`GET /api/v1/sales-orders?company_id=11111111-1111-4111-8111-111111111111&status=OPEN&page=1&page_size=20`  
Request body: none. Proposed filters: status, customer ID, sales executive ID, date range, reference ID.

```json
{"success":true,"message":"Sales Orders retrieved","data":[{"id":"88888888-8888-4888-8888-888888888888","so_number":"SO-26-27-001","customer_name":"Example Customer","status":"OPEN","order_value":"200.00","billable_amount":"200.00"}],"error":null,"meta":{"pagination":{"page":1,"page_size":20,"total_items":1,"total_pages":1,"has_next":false,"has_previous":false}}}
```

### 4. Get one Sales Order

`GET /api/v1/sales-orders/88888888-8888-4888-8888-888888888888`  
Request body: none.

```json
{"success":true,"message":"Sales Order retrieved","data":{"id":"88888888-8888-4888-8888-888888888888","company_id":"11111111-1111-4111-8111-111111111111","ref_id":"66666666-6666-4666-8666-666666666666","quotation_id":null,"so_number":"SO-26-27-001","customer_id":"22222222-2222-4222-8222-222222222222","customer_name":"Example Customer","sales_executive_id":"33333333-3333-4333-8333-333333333333","sales_executive_name":"Example Executive","status":"OPEN","so_date":"2026-12-18","is_editable":true,"order_value":"200.00","billable_amount":"200.00","billed_amount":"0.00","pending_billing_amount":"200.00","items":[{"id":"99999999-9999-4999-8999-999999999999","item_id":"44444444-4444-4444-8444-444444444444","item_name":"Example Item","qty":"2.000","price":"100.00","amount":"200.00","issued_qty":"0.000","returned_qty":"0.000","billed_qty":"0.000","status":"active"}]},"error":null,"meta":null}
```

### 5. Confirm Sales Order

`POST /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/confirm`  
Request body: none.

```json
{"success":true,"message":"Sales Order confirmed","data":{"id":"88888888-8888-4888-8888-888888888888","status":"CONFIRMED","is_editable":false,"order_value":"200.00","billable_amount":"200.00"},"error":null,"meta":null}
```

Requires at least one active item. No physical stock changes.

## 2. Delivery Challans, Samples and Material Returns

### 6. Issue a Delivery Challan

`POST /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/delivery-challans`

```json
{"request_key":"dc-issue-001","dc_date":"2026-12-19","items":[{"so_item_id":"99999999-9999-4999-8999-999999999999","qty":"1.000","facility_breakdown":[{"facility_id":"55555555-5555-4555-8555-555555555555","qty":"1.000"}]}]}
```

HTTP 201:

```json
{"success":true,"message":"Delivery Challan issued","data":{"id":"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa","so_id":"88888888-8888-4888-8888-888888888888","dc_number":"DC-26-27-001","status":"ISSUED","order_value":"100.00","items":[{"id":"bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb","so_item_id":"99999999-9999-4999-8999-999999999999","qty":"1.000","return_qty":"0.000","billed_qty":"0.000","is_deducted":true,"facility_breakdown":[{"facility_id":"55555555-5555-4555-8555-555555555555","qty":"1.000"}]}]},"error":null,"meta":null}
```

Issuing is immediate. For stock items, facility allocations must sum to qty and available stock must be enough. `is_deducted=false` and no facility breakdown for a non-stock service. Numbers are illustrative.

### 7. List Delivery Challans for an order

`GET /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/delivery-challans?page=1&page_size=20`  
Request body: none.

```json
{"success":true,"message":"Delivery Challans retrieved","data":[{"id":"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa","dc_number":"DC-26-27-001","dc_date":"2026-12-19","status":"ISSUED","order_value":"100.00","no_of_items":1}],"error":null,"meta":{"pagination":{"page":1,"page_size":20,"total_items":1,"total_pages":1,"has_next":false,"has_previous":false}}}
```

### 8. Get one Delivery Challan

`GET /api/v1/delivery-challans/aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa`  
Request body: none.

```json
{"success":true,"message":"Delivery Challan retrieved","data":{"id":"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa","so_id":"88888888-8888-4888-8888-888888888888","dc_number":"DC-26-27-001","status":"ISSUED","order_value":"100.00","items":[{"id":"bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb","so_item_id":"99999999-9999-4999-8999-999999999999","item_name":"Example Item","qty":"1.000","return_qty":"0.000","billed_qty":"0.000","final_qty":"1.000","is_deducted":true,"facility_breakdown":[{"facility_id":"55555555-5555-4555-8555-555555555555","qty":"1.000"}]}]},"error":null,"meta":null}
```

### 9. Issue a Sample

`POST /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/samples`

```json
{"request_key":"sample-issue-001","sample_date":"2026-12-19","is_billing_required":false,"follow_up_date":"2026-12-26","items":[{"so_item_id":"99999999-9999-4999-8999-999999999999","qty":"1.000","facility_breakdown":[{"facility_id":"55555555-5555-4555-8555-555555555555","qty":"1.000"}]}]}
```

HTTP 201:

```json
{"success":true,"message":"Sample issued","data":{"id":"cccccccc-cccc-4ccc-8ccc-cccccccccccc","so_id":"88888888-8888-4888-8888-888888888888","sample_number":"SMP-26-27-001","status":"ISSUED","is_billing_required":false,"follow_up_date":"2026-12-26","items":[{"id":"dddddddd-dddd-4ddd-8ddd-dddddddddddd","so_item_id":"99999999-9999-4999-8999-999999999999","qty":"1.000","return_qty":"0.000","billed_qty":"0.000"}]},"error":null,"meta":null}
```

Non-billable Samples count toward fulfilment but lower current expected billable amount. Physical stock still leaves for stock items. The example uses a separate order state from the DC examples so quantities stay within the order's pending balance.

### 10. List Samples for an order

`GET /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/samples?page=1&page_size=20`  
Request body: none.

```json
{"success":true,"message":"Samples retrieved","data":[{"id":"cccccccc-cccc-4ccc-8ccc-cccccccccccc","sample_number":"SMP-26-27-001","sample_date":"2026-12-19","status":"ISSUED","is_billing_required":false,"no_of_items":1}],"error":null,"meta":{"pagination":{"page":1,"page_size":20,"total_items":1,"total_pages":1,"has_next":false,"has_previous":false}}}
```

### 11. Get one Sample

`GET /api/v1/samples/cccccccc-cccc-4ccc-8ccc-cccccccccccc`  
Request body: none.

```json
{"success":true,"message":"Sample retrieved","data":{"id":"cccccccc-cccc-4ccc-8ccc-cccccccccccc","so_id":"88888888-8888-4888-8888-888888888888","sample_number":"SMP-26-27-001","status":"ISSUED","is_billing_required":false,"follow_up_date":"2026-12-26","items":[{"id":"dddddddd-dddd-4ddd-8ddd-dddddddddddd","so_item_id":"99999999-9999-4999-8999-999999999999","item_name":"Example Item","qty":"1.000","return_qty":"0.000","billed_qty":"0.000","final_qty":"1.000"}]},"error":null,"meta":null}
```

### 12. Post a Material Return

`POST /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/returns`

```json
{"request_key":"mr-receipt-001","type":"MATERIAL_RETURN","return_date":"2026-12-20T10:00:00+05:30","remarks":"One item received back","items":[{"source_type":"DC","source_item_id":"bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb","qty":"1.000","facility_breakdown":[{"facility_id":"55555555-5555-4555-8555-555555555555","qty":"1.000"}]}]}
```

HTTP 201:

```json
{"success":true,"message":"Material Return posted","data":{"id":"03030303-0303-4303-8303-030303030303","so_id":"88888888-8888-4888-8888-888888888888","return_number":"MR-26-27-001","type":"MATERIAL_RETURN","items":[{"id":"04040404-0404-4404-8404-040404040404","source_type":"DC","source_item_id":"bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb","so_item_id":"99999999-9999-4999-8999-999999999999","qty":"1.000","facility_breakdown":[{"facility_id":"55555555-5555-4555-8555-555555555555","qty":"1.000"}]}]},"error":null,"meta":null}
```

The user chooses the exact DC/Sample line. The backend derives its order item, validates eligibility and restores stock once where tracked. It does not reopen pending issue.

### 13. List returns for an order

`GET /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/returns?type=MATERIAL_RETURN&page=1&page_size=20`  
Request body: none. `type` can be omitted to include both return kinds.

```json
{"success":true,"message":"Returns retrieved","data":[{"id":"03030303-0303-4303-8303-030303030303","return_number":"MR-26-27-001","type":"MATERIAL_RETURN","return_date":"2026-12-20T04:30:00Z","no_of_items":1}],"error":null,"meta":{"pagination":{"page":1,"page_size":20,"total_items":1,"total_pages":1,"has_next":false,"has_previous":false}}}
```

### 14. Read the Material Ledger

`GET /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/material-ledger?page=1&page_size=20`  
Request body: none.

```json
{"success":true,"message":"Material Ledger retrieved","data":[{"id":"12121212-1212-4212-8212-121212121212","transaction_type":"DC","transaction_id":"DC-26-27-001","so_item_id":"99999999-9999-4999-8999-999999999999","qty":"1.000","issued":"1.000","returned":"0.000","billed":"0.000","running_net":"1.000","running_unbilled":"1.000"}],"error":null,"meta":{"pagination":{"page":1,"page_size":20,"total_items":1,"total_pages":1,"has_next":false,"has_previous":false}}}
```

Ledger balances are historical running values, ordered by transaction timestamp then stable event ID. This read never moves stock.

## 3. Final Orders, Submit All and Tally

### 15. Bill selected slips

`POST /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/final-orders`

```json
{"request_key":"bill-selected-001","selected_slips":[{"type":"DC","id":"aaaaaaaa-aaaa-4aaa-8aaa-aaaaaaaaaaaa"},{"type":"SAMPLE","id":"abababab-abab-4aba-8aba-abababababab"}],"accessories":[]}
```

HTTP 201:

```json
{"success":true,"message":"Final Order submitted","data":{"id":"01010101-0101-4101-8101-010101010101","so_id":"88888888-8888-4888-8888-888888888888","fo_number":"FO-26-27-001","status":"SUBMITTED","order_value":"200.00","items":[{"id":"02020202-0202-4202-8202-020202020202","so_item_id":"99999999-9999-4999-8999-999999999999","qty":"2.000","price":"100.00","amount":"200.00","sources":[{"source_type":"DC","source_item_id":"bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb","qty":"1.000"},{"source_type":"SAMPLE","source_item_id":"bcbcbcbc-bcbc-4bcb-8bcb-bcbcbcbcbcbc","qty":"1.000"}]}]},"error":null,"meta":null}
```

This illustration uses a **different, billable Sample** from the earlier non-billable example. Both selected slips are unreturned and not previously billed. Every selected slip's full eligible remainder is taken. Previously issued stock is not deducted again. Multiple slips from another order are rejected. A `SUBMITTED` Final Order is read-only.

### 16. Submit the whole Sales Order

`POST /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/submit-all`

```json
{"request_key":"submit-all-001","regular_allocations":[{"so_item_id":"99999999-9999-4999-8999-999999999999","facility_breakdown":[{"facility_id":"55555555-5555-4555-8555-555555555555","qty":"1.000"}]}],"accessories":[]}
```

HTTP 200:

```json
{"success":true,"message":"Sales Order submitted","data":{"sales_order_id":"88888888-8888-4888-8888-888888888888","status":"SUBMITTED","regular_order_id":"eeeeeeee-eeee-4eee-8eee-eeeeeeeeeeee","final_order_id":"01010101-0101-4101-8101-010101010101","newly_issued_qty":"1.000","newly_billed_amount":"200.00"},"error":null,"meta":null}
```

The backend calculates each Regular qty as ordered minus originally issued; the client only supplies its facility split. Stock moves only for that new Regular issue and any approved accessory consumption. Existing DC/Sample issues are billed without another stock move. When there is nothing new to bill, `final_order_id` is `null`, `newly_billed_amount` is `"0.00"`, and no empty Final Order or Regular is created. Final order closing status follows existing Tally links.

For service accessory consumption on either billing request, replace `accessories: []` with, for example:

```json
{"accessories":[{"service_so_item_id":"99999999-9999-4999-8999-999999999999","accessory_item_id":"44444444-4444-4444-8444-444444444444","qty":"1.000","facility_breakdown":[{"facility_id":"55555555-5555-4555-8555-555555555555","qty":"1.000"}]}]}
```

This fragment uses illustrative IDs; in a real request the service line and accessory must be distinct valid records. The accessory data contract and UI trigger still require confirmation.

### 17. List Final Orders for an order

`GET /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/final-orders?page=1&page_size=20`  
Request body: none.

```json
{"success":true,"message":"Final Orders retrieved","data":[{"id":"01010101-0101-4101-8101-010101010101","fo_number":"FO-26-27-001","status":"SUBMITTED","order_value":"200.00","tally_invoice_number":null}],"error":null,"meta":{"pagination":{"page":1,"page_size":20,"total_items":1,"total_pages":1,"has_next":false,"has_previous":false}}}
```

### 18. Get one Final Order

`GET /api/v1/final-orders/01010101-0101-4101-8101-010101010101`  
Request body: none.

```json
{"success":true,"message":"Final Order retrieved","data":{"id":"01010101-0101-4101-8101-010101010101","so_id":"88888888-8888-4888-8888-888888888888","fo_number":"FO-26-27-001","status":"SUBMITTED","order_value":"200.00","tally_invoice_number":null,"items":[{"id":"02020202-0202-4202-8202-020202020202","so_item_id":"99999999-9999-4999-8999-999999999999","item_name":"Example Item","qty":"2.000","price":"100.00","amount":"200.00","sources":[{"source_type":"DC","source_item_id":"bbbbbbbb-bbbb-4bbb-8bbb-bbbbbbbbbbbb","qty":"1.000"},{"source_type":"SAMPLE","source_item_id":"bcbcbcbc-bcbc-4bcb-8bcb-bcbcbcbcbcbc","qty":"1.000"}]}],"accessories":[]},"error":null,"meta":null}
```

### 19. Link the actual Tally invoice

`POST /api/v1/final-orders/01010101-0101-4101-8101-010101010101/tally-link`

```json
{"tally_invoice_number":"TALLY/2026/001"}
```

```json
{"success":true,"message":"Tally invoice linked","data":{"id":"01010101-0101-4101-8101-010101010101","status":"INVOICED","tally_invoice_number":"TALLY/2026/001","order_value":"200.00"},"error":null,"meta":null}
```

Only invoice identity/status change. No stock or second billing entry. Exact invoice uniqueness scope needs confirmation.

## 4. Sales Returns, payments and expenses

### 20. Post a Sales Return

`POST /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/returns`

```json
{"request_key":"sr-receipt-001","type":"SALES_RETURN","return_date":"2026-12-28T11:00:00+05:30","items":[{"source_type":"FINAL_ORDER","source_item_id":"02020202-0202-4202-8202-020202020202","qty":"1.000","facility_breakdown":[{"facility_id":"55555555-5555-4555-8555-555555555555","qty":"1.000"}]}]}
```

HTTP 201:

```json
{"success":true,"message":"Sales Return posted","data":{"id":"13131313-1313-4313-8313-131313131313","so_id":"88888888-8888-4888-8888-888888888888","return_number":"SR-26-27-001","type":"SALES_RETURN","items":[{"id":"14141414-1414-4414-8414-141414141414","source_type":"FINAL_ORDER","source_item_id":"02020202-0202-4202-8202-020202020202","qty":"1.000"}]},"error":null,"meta":null}
```

Requires a linked `INVOICED` Final Order and remaining returnable quantity on that exact line. Restores eligible physical stock. Does not automatically issue a Credit Note or refund and does not change the parent order's issued/returned/billed counters.

### 21. Post a payment or financial adjustment

`POST /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/payments`

```json
{"request_key":"receipt-001","transaction_type":"RECEIVED","transaction_date":"2026-12-19T10:00:00+05:30","amount":"50.00","payment_mode":"UPI","ref_id":"UTR-12345","remarks":"Advance"}
```

HTTP 201:

```json
{"success":true,"message":"Payment posted","data":{"id":"05050505-0505-4505-8505-050505050505","so_id":"88888888-8888-4888-8888-888888888888","transaction_id":"RCV-26-27-001","flow_type":"MONEY_IN","transaction_type":"RECEIVED","amount":"50.00","payment_mode":"UPI","ref_id":"UTR-12345"},"error":null,"meta":null}
```

For a refund, use `transaction_type: "REFUND"`, a real payment mode and an actual money-out amount. For a Credit Note, use `transaction_type: "CREDIT_NOTE"`, `payment_mode: null`, and a unique approved `credit_source_id`; `flow_type` is derived by the server. Posting is immediate. Entitlement and correction rules still need confirmation.

### 22. List posted payments

`GET /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/payments?page=1&page_size=20`  
Request body: none.

```json
{"success":true,"message":"Payments retrieved","data":[{"id":"05050505-0505-4505-8505-050505050505","transaction_id":"RCV-26-27-001","transaction_type":"RECEIVED","flow_type":"MONEY_IN","amount":"50.00","payment_mode":"UPI"}],"error":null,"meta":{"pagination":{"page":1,"page_size":20,"total_items":1,"total_pages":1,"has_next":false,"has_previous":false}}}
```

### 23. Read combined Billing and Payments Ledger

`GET /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/billing-ledger?page=1&page_size=20`  
Request body: none.

```json
{"success":true,"message":"Billing Ledger retrieved","data":[{"event_id":"01010101-0101-4101-8101-010101010101","transaction_id":"FO-26-27-001","type":"FINAL_ORDER","billed":"200.00","money_in":"0.00","money_out":"0.00","adjustment":"0.00","running_balance":"200.00"},{"event_id":"05050505-0505-4505-8505-050505050505","transaction_id":"RCV-26-27-001","type":"RECEIVED","billed":"0.00","money_in":"50.00","money_out":"0.00","adjustment":"0.00","running_balance":"150.00"}],"error":null,"meta":{"pagination":{"page":1,"page_size":20,"total_items":2,"total_pages":1,"has_next":false,"has_previous":false}}}
```

Rows are sorted by event time and a stable tie-breaker. Linking Tally does not add another charge row. An advance before billing can produce a negative running balance.

### 24. Record an expense

`POST /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/expenses`

```json
{"type":"Transport","amount":"500.00","date":"2026-12-19","ref_id":"RECEIPT-42","remarks":"Delivery vehicle"}
```

HTTP 201:

```json
{"success":true,"message":"Expense recorded","data":{"id":"06060606-0606-4606-8606-060606060606","so_id":"88888888-8888-4888-8888-888888888888","type":"Transport","amount":"500.00","date":"2026-12-19","ref_id":"RECEIPT-42","remarks":"Delivery vehicle"},"error":null,"meta":null}
```

Expenses do not change stock, order value or customer balance.

### 25. List expenses

`GET /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/expenses?page=1&page_size=20`  
Request body: none.

```json
{"success":true,"message":"Expenses retrieved","data":[{"id":"06060606-0606-4606-8606-060606060606","type":"Transport","amount":"500.00","date":"2026-12-19","ref_id":"RECEIPT-42"}],"error":null,"meta":{"pagination":{"page":1,"page_size":20,"total_items":1,"total_pages":1,"has_next":false,"has_previous":false}}}
```

## 5. Edit approval and cancellation

### 26. Request confirmed-order edit access

`POST /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/edit-requests`

```json
{"reason":"Correct unit price before billing"}
```

HTTP 201:

```json
{"success":true,"message":"Edit request submitted","data":{"id":"07070707-0707-4707-8707-070707070707","so_id":"88888888-8888-4888-8888-888888888888","request_number":"REQ-26-27-001","requested_by":"33333333-3333-4333-8333-333333333333","reason":"Correct unit price before billing","status":"PENDING"},"error":null,"meta":null}
```

The actor is taken from the cookie session; no requester ID appears in the request. A request grants no editing ability until an authorized superior approves it.

### 27. Check current edit access

`GET /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/edit-permission`  
Request body: none.

```json
{"success":true,"message":"Edit access retrieved","data":{"so_id":"88888888-8888-4888-8888-888888888888","can_edit":true,"reason":"approved_request","approval_request_id":"07070707-0707-4707-8707-070707070707","expires_at":null},"error":null,"meta":null}
```

This is calculated for the **current logged-in user**. Another user sees `can_edit:false` even if `sales_orders.is_editable` is true.

### 28. List edit requests for an authorized reviewer

`GET /api/v1/edit-requests?company_id=11111111-1111-4111-8111-111111111111&status=PENDING&page=1&page_size=20`  
Request body: none.

```json
{"success":true,"message":"Edit requests retrieved","data":[{"id":"07070707-0707-4707-8707-070707070707","request_number":"REQ-26-27-001","so_id":"88888888-8888-4888-8888-888888888888","requested_by":"33333333-3333-4333-8333-333333333333","reason":"Correct unit price before billing","status":"PENDING"}],"error":null,"meta":{"pagination":{"page":1,"page_size":20,"total_items":1,"total_pages":1,"has_next":false,"has_previous":false}}}
```

Only requests visible under company membership, order scope and the existing superior hierarchy appear.

### 29. Approve an edit request

`POST /api/v1/edit-requests/07070707-0707-4707-8707-070707070707/approve`

```json
{"remarks":"Approved for price correction"}
```

```json
{"success":true,"message":"Edit request approved","data":{"id":"07070707-0707-4707-8707-070707070707","so_id":"88888888-8888-4888-8888-888888888888","status":"APPROVED","responded_by":"11111111-2222-4333-8444-555555555555","remarks":"Approved for price correction","used_at":null,"expires_at":null},"error":null,"meta":null}
```

The reviewer comes from the session. Approval sets the order-level flag but only the original requester can use the grant. Expiry duration is not settled.

### 30. Reject an edit request

`POST /api/v1/edit-requests/07070707-0707-4707-8707-070707070707/reject`

```json
{"remarks":"Price already agreed with customer"}
```

```json
{"success":true,"message":"Edit request rejected","data":{"id":"07070707-0707-4707-8707-070707070707","so_id":"88888888-8888-4888-8888-888888888888","status":"REJECTED","responded_by":"11111111-2222-4333-8444-555555555555","remarks":"Price already agreed with customer"},"error":null,"meta":null}
```

Approval and rejection examples represent alternative outcomes of the same pending request; they cannot both happen to one saved request.

### 31. Save eligible Sales Order edits

`PATCH /api/v1/sales-orders/88888888-8888-4888-8888-888888888888`

```json
{"approval_request_id":"07070707-0707-4707-8707-070707070707","price_updates":[{"so_item_id":"99999999-9999-4999-8999-999999999999","price":"110.00"}],"remove_item_ids":[]}
```

```json
{"success":true,"message":"Sales Order updated","data":{"id":"88888888-8888-4888-8888-888888888888","status":"CONFIRMED","order_value":"200.00","billable_amount":"220.00","is_editable":false,"approval_request_status":"USED","items":[{"id":"99999999-9999-4999-8999-999999999999","qty":"2.000","price":"110.00","amount":"220.00","status":"active"}]},"error":null,"meta":null}
```

For an `OPEN` order, omit `approval_request_id` and use normal order access. For a `CONFIRMED` order, the exact approved requester and request are required. No quantity or issued/billed counter edits. Do not delete the last active line or change a price already allocated to a Final Order. Posted Final Orders retain their own price and amount snapshots. Failed validation does not consume approval.

### 32. Cancel an eligible Sales Order

`POST /api/v1/sales-orders/88888888-8888-4888-8888-888888888888/cancel`

```json
{"reason":"Customer withdrew before fulfilment"}
```

```json
{"success":true,"message":"Sales Order cancelled","data":{"id":"88888888-8888-4888-8888-888888888888","status":"CANCELLED","is_editable":false,"reason":"Customer withdrew before fulfilment"},"error":null,"meta":null}
```

Cancellation is allowed only before action or after every issued unit is materially returned, with no active/invoiced Final Order. It cannot be used to undo a Sales Return or a posted invoice. Payment history remains.

## Example errors and validation

Missing `company_id` on a top-level list/create returns 422 with the shared `VALIDATION_ERROR` envelope. A missing or inaccessible record returns 404. Wrong user, company or superior authority returns 403/404 according to the existing access convention. A duplicate request key with changed payload, already billed slip, stale status, or insufficient stock returns an appropriate 409 or 422 and **no partial write**. Example:

```json
{"success":false,"message":"Source slip was already billed","data":null,"error":{"code":"HTTP_409","details":[]},"meta":null}
```

## Contract decisions still open

1. Exact document number prefixes/formats and company/FY scope. Numbers in samples are illustrative.
2. Sales Order permission codes versus existing reference visibility; the contract assumes company access plus current reference/executive/superior scope until decided.
3. Quotation split meaning, return destination rules, service accessory trigger and payload, Tally invoice uniqueness, Credit Note entitlement/refund correction policy, Activities integration and approval expiry.
4. Whether `CLOSED_NO_INVOICE` is the final status label and whether an OPEN order allows the same price/remove payload without approval.

## 6. Existing quotation endpoints changed by Phase 1

These four routes already exist, but **their current discount/GST behavior differs from the proposed contract below**. The revised samples take effect only when Phase 1 is implemented. All prices are GST-inclusive and `discount_amount` is absent from requests and responses.

### 33. Create a direct quotation with inclusive prices

`POST /api/v1/quotations?company_id=11111111-1111-4111-8111-111111111111`

```json
{"customer_id":"22222222-2222-4222-8222-222222222222","sales_executive_id":"33333333-3333-4333-8333-333333333333","backup_executive_id":[],"is_credit":false,"quotation_date":"2026-12-18","items":[{"item_id":"44444444-4444-4444-8444-444444444444","qty":"2.000","price":"100.00","splits":[]}]}
```

HTTP 201:

```json
{"success":true,"message":"Quotation created","data":{"id":"77777777-7777-4777-8777-777777777777","ref_id":"66666666-6666-4666-8666-666666666666","quotation_no":"QTN-26-27-001","status":"draft","subtotal":"200.00","taxable_amount":"181.82","tax_amount":"18.18","order_value":"200.00","items":[{"id":"16161616-1616-4616-8616-161616161616","item_id":"44444444-4444-4444-8444-444444444444","qty":"2.000","price":"100.00","amount":"200.00","gst_rate":"10.0000","taxable_amount":"181.82","tax_amount":"18.18","splits":[]}]},"error":null,"meta":null}
```

This assumes the example Item Master GST text is `10`. No tax is added to the entered ₹100 unit price. The reference is created automatically.

### 34. List quotations with revised totals

`GET /api/v1/quotations?company_id=11111111-1111-4111-8111-111111111111&page=1&page_size=20`  
Request body: none.

```json
{"success":true,"message":"Quotations retrieved","data":[{"id":"77777777-7777-4777-8777-777777777777","quotation_no":"QTN-26-27-001","status":"draft","customer_name":"Example Customer","subtotal":"200.00","taxable_amount":"181.82","tax_amount":"18.18","order_value":"200.00"}],"error":null,"meta":{"pagination":{"page":1,"page_size":20,"total_items":1,"total_pages":1,"has_next":false,"has_previous":false}}}
```

### 35. Get a quotation with revised line totals

`GET /api/v1/quotations/77777777-7777-4777-8777-777777777777`  
Request body: none.

```json
{"success":true,"message":"Quotation retrieved","data":{"id":"77777777-7777-4777-8777-777777777777","ref_id":"66666666-6666-4666-8666-666666666666","quotation_no":"QTN-26-27-001","status":"draft","customer_name":"Example Customer","subtotal":"200.00","taxable_amount":"181.82","tax_amount":"18.18","order_value":"200.00","items":[{"id":"16161616-1616-4616-8616-161616161616","item_name":"Example Item","qty":"2.000","price":"100.00","amount":"200.00","gst_rate":"10.0000","taxable_amount":"181.82","tax_amount":"18.18","splits":[]}]},"error":null,"meta":null}
```

### 36. Edit draft quotation line prices or splits

`PATCH /api/v1/quotations/77777777-7777-4777-8777-777777777777`

```json
{"items":[{"id":"16161616-1616-4616-8616-161616161616","price":"100.00","splits":[{"split_key":"batch-A","qty":"2.000"}]}]}
```

```json
{"success":true,"message":"Quotation updated","data":{"id":"77777777-7777-4777-8777-777777777777","status":"draft","subtotal":"200.00","taxable_amount":"181.82","tax_amount":"18.18","order_value":"200.00","items":[{"id":"16161616-1616-4616-8616-161616161616","qty":"2.000","price":"100.00","gst_rate":"10.0000","taxable_amount":"181.82","tax_amount":"18.18","splits":[{"split_key":"batch-A","qty":"2.000"}]}]},"error":null,"meta":null}
```

Omitting `splits` keeps existing splits; sending `[]` clears them; sending an array replaces them. Any nonempty split quantities must total the item qty. The removed discount field is rejected.

Before implementing a phase, settle its open decisions, freeze that phase's Pydantic request/read schemas, and update these examples to match. No request example above should be treated as an already available API.
