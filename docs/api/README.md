# Stock API docs

Base path: `/api/v1`

All routes require login cookies. POST/PATCH routes require the `X-CSRF-Token` header. Company-scoped creates and lists take `company_id` as a UUID query parameter. Responses use the standard envelope:

```json
{
  "success": true,
  "message": "...",
  "data": {},
  "error": null,
  "meta": null
}
```

List responses include `meta.pagination` with `page`, `page_size`, `total_items`, `total_pages`, `has_next`, and `has_previous`.

- [GRNs](grns.md): create, list, get by ID, patch, submit, cancel.
- [Inventory](inventory.md): get inventory grouped by item with per-facility balances.
- [Stock adjustments](stock-adjustments.md): create, list, get by ID.
- [Transfers](transfers.md): create, list, get by ID.
- [References](references.md): list references, get reference by ID, get enquiry, get quotation.

Permissions: reads require `stock.view`; writes require `stock.manage`. Reference and enquiry/quotation routes are limited to visible executives/superiors and accessible companies.
