import os

os.environ.setdefault("DATABASE_URL", "postgresql+psycopg://arakh:arakh@localhost:5432/arakh")

from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient

from app.core.exceptions import register_exception_handlers
from app.main import app
from app.shared.pagination import (
    ListMeta,
    ListResponse,
    Pagination,
    PaginationParams,
    pagination_meta,
)


def test_health_contract():
    response = TestClient(app).get("/api/v1/health")
    assert response.status_code == 200
    assert response.json() == {
        "success": True, "message": "Service is healthy", "data": {"status": "ok"},
        "error": None, "meta": None,
    }


def test_pagination_contract_and_validation():
    test_app = FastAPI()
    register_exception_handlers(test_app)

    @test_app.get("/items", response_model=ListResponse[int])
    def items(pagination: Pagination):
        return ListResponse[int](message="Items retrieved", data=[],
                                 meta=ListMeta(pagination=pagination_meta(pagination, 0)))

    client = TestClient(test_app)
    result = client.get("/items").json()
    assert result["meta"]["pagination"] == {
        "page": 1, "page_size": 20, "total_items": 0, "total_pages": 0,
        "has_next": False, "has_previous": False,
    }
    invalid = client.get("/items?page_size=101")
    assert invalid.status_code == 422
    assert invalid.json()["error"]["code"] == "VALIDATION_ERROR"
    assert invalid.json()["data"] is None


def test_pagination_boundaries():
    meta = pagination_meta(PaginationParams(page=4, page_size=10), 21)
    assert (meta.total_pages, meta.has_next, meta.has_previous) == (3, False, True)
    assert not pagination_meta(PaginationParams(page=2), 0).has_previous


def test_http_error_contract():
    test_app = FastAPI()
    register_exception_handlers(test_app)

    @test_app.get("/restricted")
    def restricted():
        raise HTTPException(status_code=401, detail="Authentication required",
                            headers={"WWW-Authenticate": "Bearer"})

    response = TestClient(test_app).get("/restricted")
    assert response.status_code == 401
    assert response.headers["www-authenticate"] == "Bearer"
    assert response.json()["error"] == {"code": "HTTP_401", "details": []}
