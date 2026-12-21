from fastapi import APIRouter

from app.api.v1.stock import adjustments, grns, inventory, movements, transfers

router = APIRouter(prefix="/stock")
router.include_router(grns.router, tags=["Stock - GRNs"])
router.include_router(inventory.router, tags=["Stock - Inventory"])
router.include_router(movements.router, tags=["Stock - Movements"])
router.include_router(adjustments.router, tags=["Stock - Adjustments"])
router.include_router(transfers.router, tags=["Stock - Transfers"])
