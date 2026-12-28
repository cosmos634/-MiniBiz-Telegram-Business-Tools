from .admin import router as admin_router
from .catalog_admin import router as catalog_admin_router
from .user import router as user_router

__all__ = ["admin_router", "catalog_admin_router", "user_router"]
