# API contracts

These files document the current implemented API. The base path is `/api/v1`; locally the application is available at `http://localhost:8000` when started. FastAPI also exposes interactive documentation at `/docs` and its OpenAPI schema at `/openapi.json`.

**Proposed, not implemented:** [Sales Order API contract](sales-orders.md) has sample requests and responses for the planned Sales Order, fulfilment, billing, returns, payment, expense and edit-approval endpoints. It is linked to the repository's Sales Order flow, implementation plan and database schema.

- [Common conventions](common.md): authentication, CSRF, response envelopes, errors and pagination.
- [Request and response examples for every endpoint](examples.md).
- [Authentication and access contracts](access.md): health, login, users, companies, roles, permissions and login history.
- [Masters contracts](masters.md): company-owned customers, items, suppliers and facilities, including conversions and item image uploads.
- [Stock contracts](stock.md): GRNs, inventory, movements, adjustments and facility transfers.
- [Companies, roles and password changes](companies-roles-password.md) collects the frontend request details for these endpoints.

Use placeholder UUIDs and examples as illustrations; use actual values from your environment. Review and update the contracts whenever API behavior changes.

- [Enquiries, extractions, references and quotations](enquiries.md): implemented endpoints with sample requests/responses captured against disposable PostgreSQL (providers simulated). Enquiry GET by ID includes its items.

## Module API docs

Focused per-module docs with sample requests and responses live in [`docs/api/`](../api/README.md):

- [GRNs](../api/grns.md)
- [Inventory](../api/inventory.md)
- [Stock adjustments](../api/stock-adjustments.md)
- [Transfers](../api/transfers.md)
- [References](../api/references.md)
