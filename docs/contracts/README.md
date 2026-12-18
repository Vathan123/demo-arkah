# API contracts

These files document the current implemented API. The base path is `/api/v1`; locally the application is available at `http://localhost:8000` when started. FastAPI also exposes interactive documentation at `/docs` and its OpenAPI schema at `/openapi.json`.

- [Common conventions](common.md): authentication, CSRF, response envelopes, errors and pagination.
- [Request and response examples for every endpoint](examples.md).
- [Authentication and access contracts](access.md): health, login, users, companies, roles, permissions and login history.

Use placeholder UUIDs and examples as illustrations; use actual values from your environment. Review and update the contracts whenever API behavior changes.
