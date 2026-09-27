from fastapi import APIRouter, Depends
from app.api.deps import get_current_user, get_db
from app.schemas.risk import RiskCalculateRequest
from app.services.risk_service import RiskService
router = APIRouter(prefix='/risk', tags=['Risk'])

@router.post('/calculate')
async def calculate(payload: RiskCalculateRequest, user=Depends(get_current_user), db=Depends(get_db)):
    return await RiskService(db).calculate(payload.lat, payload.lon, payload.place_name, payload.refresh_external)
