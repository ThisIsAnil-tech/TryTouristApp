from fastapi import APIRouter, Depends, Query
from app.api.deps import get_current_user, get_db
from app.schemas.risk import RiskCalculateRequest
from app.services.risk_service import RiskService
router = APIRouter(prefix='/risk', tags=['Risk'])

@router.post('/calculate')
async def calculate(payload: RiskCalculateRequest, user=Depends(get_current_user), db=Depends(get_db)):
    return await RiskService(db).calculate(payload.lat, payload.lon, payload.place_name, payload.refresh_external)

@router.get('/current')
async def current(lat: float = Query(ge=-90, le=90), lon: float = Query(ge=-180, le=180), user=Depends(get_current_user), db=Depends(get_db)):
    """Zone risk for the phone's Local Risk Cache; served from the Risk Score Database when fresh."""
    return await RiskService(db).calculate(lat, lon)
