from fastapi import APIRouter

from app.api.v1 import auth, health, logins, master_search, roles, system, users
from app.api.v1.masters import customers, facilities, items, suppliers
from app.api.v1.stock import router as stock_router
from app.api.v1.enquiries import router as enquiry_router
from app.api.v1.quotations import router as quotation_router
from app.api.v1.references import router as reference_router
from app.api.v1.extractions import router as extraction_router

api_router = APIRouter(prefix="/api/v1")
api_router.include_router(health.router, tags=["Health"])
api_router.include_router(auth.router, tags=["Authentication"])
api_router.include_router(system.router, tags=["System jobs"])
api_router.include_router(roles.router, tags=["Roles"])
api_router.include_router(users.router, tags=["Users"])
api_router.include_router(logins.router, tags=["Login history"])
api_router.include_router(customers.router, tags=["Masters - Customers"])
api_router.include_router(items.router, tags=["Masters - Items"])
api_router.include_router(suppliers.router, tags=["Masters - Suppliers"])
api_router.include_router(facilities.router, tags=["Masters - Facilities"])
api_router.include_router(master_search.router, tags=["Masters - Search"])
api_router.include_router(stock_router, tags=["Stock"])
api_router.include_router(enquiry_router, tags=["Sales - Enquiries"])

api_router.include_router(quotation_router, tags=["Sales - Quotations"])
api_router.include_router(reference_router, tags=["Sales - References"])
api_router.include_router(extraction_router, tags=["Sales - Extractions"])
