from fastapi import APIRouter, Depends, Header, HTTPException
from app.api.deps import get_db, require_admin
from app.integrations.mesh_gateway import verify_gateway_secret
from app.utils.ids import new_id
from app.utils.time import utcnow
from app.utils.validation import reject_nosql_keys
router = APIRouter(prefix='/mesh', tags=['Mesh'])

@router.post('/relay')
async def relay(payload: dict, x_mesh_gateway_secret: str | None = Header(default=None), db=Depends(get_db)):
    if not x_mesh_gateway_secret or not verify_gateway_secret(x_mesh_gateway_secret):
        raise HTTPException(401, 'Invalid mesh gateway credential')
    payload = reject_nosql_keys(payload)
    message_id = payload.get('message_id') or new_id('mesh')
    existing = await db.mesh_messages.find_one({'message_id': message_id})
    if existing:
        return {'message_id': message_id, 'status': 'duplicate'}
    doc = {'message_id': message_id, 'status': 'received', 'payload': payload, 'received_at': utcnow()}
    await db.mesh_messages.insert_one(doc)
    return {'message_id': message_id, 'status': 'received'}

@router.get('/admin')
async def admin_mesh(_: dict = Depends(require_admin), db=Depends(get_db)):
    return [x async for x in db.mesh_messages.find({}, {'_id':0}).sort('received_at', -1).limit(200)]
