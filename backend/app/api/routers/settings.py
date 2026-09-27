from fastapi import APIRouter, Depends
from app.api.deps import get_db, require_admin
from app.schemas.settings import SafeSystemSettings
from app.utils.time import utcnow
router = APIRouter(prefix='/settings', tags=['Settings'])
DEFAULTS = SafeSystemSettings().model_dump()

@router.get('')
async def get_settings(_: dict = Depends(require_admin), db=Depends(get_db)):
    stored = await db.system_settings.find_one({'key': 'safe_settings'}, {'_id':0})
    return stored['value'] if stored else DEFAULTS

@router.put('')
async def put_settings(payload: SafeSystemSettings, _: dict = Depends(require_admin), db=Depends(get_db)):
    await db.system_settings.update_one({'key':'safe_settings'}, {'$set': {'key':'safe_settings','value': payload.model_dump(), 'updated_at': utcnow()}}, upsert=True)
    return payload.model_dump()
