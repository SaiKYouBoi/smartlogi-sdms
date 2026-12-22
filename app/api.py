from fastapi import APIRouter, Depends

from app.modules.couriers.router import router as couriers_router
from app.modules.delivery_history.router import router as history_router
from app.modules.parcels.router import me_router
from app.modules.parcels.router import router as parcels_router
from app.modules.recipients.router import router as recipients_router
from app.modules.sender_clients.router import router as sender_clients_router
from app.modules.zones.router import router as zones_router
from app.modules.chatbot.router import router as chatbot_router
from app.modules.auth.account_router import router as account_router
from app.modules.auth.dependencies import get_current_user, require_roles
from app.modules.auth.roles import Role
from app.core.schemas import ErrorResponse

api_router = APIRouter(
    prefix="/api/v1", dependencies=[Depends(get_current_user)],
    responses={code: {"model": ErrorResponse} for code in (401, 403)},
)
manager_only = [Depends(require_roles(Role.GESTIONNAIRE))]
api_router.include_router(sender_clients_router, prefix="/sender-clients", tags=["Sender clients"], dependencies=manager_only)
api_router.include_router(recipients_router, prefix="/recipients", tags=["Recipients"], dependencies=manager_only)
api_router.include_router(couriers_router, prefix="/couriers", tags=["Couriers"], dependencies=manager_only)
api_router.include_router(zones_router, prefix="/zones", tags=["Zones"], dependencies=manager_only)
api_router.include_router(parcels_router, prefix="/parcels", tags=["Parcels"])
api_router.include_router(me_router, prefix="/me", tags=["Personal parcels"])
api_router.include_router(history_router, prefix="/parcels", tags=["Delivery history"])
api_router.include_router(chatbot_router, prefix="/chatbot", tags=["Chatbot"])
api_router.include_router(account_router, prefix="/courier-accounts", tags=["Courier accounts"])