from fastapi import APIRouter, Depends
from motor.motor_asyncio import AsyncIOMotorDatabase
from app.core.database import get_db
from app.models.user import UserInDB
from app.api.deps import get_current_admin

router = APIRouter()

@router.get("/summary")
async def get_dashboard_summary(
    current_user: UserInDB = Depends(get_current_admin),
    db: AsyncIOMotorDatabase = Depends(get_db)
):
    tourists_count = await db.users.count_documents({"role": "tourist"})
    sos_events_count = await db.sos_events.count_documents({})
    # Mock active devices as tourists for now
    
    return {
        "tourists": tourists_count,
        "active_devices": tourists_count,
        "sos_events": sos_events_count,
        "mesh_gateways": 0,
        "status": "Healthy (Connected)"
    }
