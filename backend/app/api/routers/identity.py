from fastapi import APIRouter, Depends, HTTPException
from app.api.deps import get_db, get_current_user, require_admin
from app.blockchain.contract import ContractError
from app.blockchain.keys import ledger_public_key_b64
from app.blockchain.ledger import Ledger
from app.schemas.identity import EmergencyIdentity
from app.services.audit_service import audit
from app.services.identity_service import IdentityService

router = APIRouter(prefix='/identity', tags=['Emergency identity'])
ledger_router = APIRouter(prefix='/ledger', tags=['Ledger'])


async def require_responder(user=Depends(get_current_user)):
    if user.get('role') != 'responder':
        raise HTTPException(403, 'Emergency responder role required')
    return user


@router.put('/me')
async def put_identity(payload: EmergencyIdentity, user=Depends(get_current_user), db=Depends(get_db)):
    return await IdentityService(db).upsert(user['public_id'], payload.model_dump())


@router.get('/me')
async def get_identity(user=Depends(get_current_user), db=Depends(get_db)):
    result = await IdentityService(db).get_own(user['public_id'])
    if result is None:
        raise HTTPException(404, 'No emergency identity registered')
    return result


@router.post('/responders/{user_id}/verify')
async def verify_responder(user_id: str, admin=Depends(require_admin), db=Depends(get_db)):
    target = await db.users.find_one({'public_id': user_id}, {'_id': 0, 'role': 1})
    if not target:
        raise HTTPException(404, 'User not found')
    if target['role'] == 'admin':
        raise HTTPException(409, 'Administrators cannot act as responders')
    await db.users.update_one({'public_id': user_id}, {'$set': {'role': 'responder'}})
    block = await IdentityService(db).contract.verify_responder(user_id, admin['public_id'])
    await audit(db, admin['public_id'], 'verify_responder', 'user', user_id, {'block_index': block['index']})
    return {'user_id': user_id, 'role': 'responder', 'block_index': block['index']}


@router.post('/responders/{user_id}/revoke')
async def revoke_responder(user_id: str, admin=Depends(require_admin), db=Depends(get_db)):
    await db.users.update_one({'public_id': user_id, 'role': 'responder'}, {'$set': {'role': 'tourist'}})
    block = await IdentityService(db).contract.revoke_responder(user_id, admin['public_id'])
    await audit(db, admin['public_id'], 'revoke_responder', 'user', user_id, {'block_index': block['index']})
    return {'user_id': user_id, 'role': 'tourist', 'block_index': block['index']}


@router.get('/emergencies/active')
async def active_emergencies(user=Depends(get_current_user), db=Depends(get_db)):
    if user.get('role') not in ('responder', 'admin'):
        raise HTTPException(403, 'Responder or admin role required')
    projection = {'_id': 0, 'event_id_public': 1, 'trigger_source': 1, 'lat': 1, 'lon': 1, 'status': 1, 'created_at': 1, 'risk_score': 1, 'user_id': 1}
    return [x async for x in db.sos_events.find({'status': {'$in': ['processing', 'delivered', 'partial']}}, projection).sort('created_at', -1).limit(100)]


@router.post('/emergencies/{event_id}/access')
async def request_access(event_id: str, responder=Depends(require_responder), db=Depends(get_db)):
    try:
        grant = await IdentityService(db).contract.request_access(event_id, responder['public_id'])
    except ContractError as exc:
        await audit(db, responder['public_id'], 'emergency_access_denied', 'sos_event', event_id, {'reason': str(exc)})
        raise HTTPException(403, str(exc)) from exc
    await audit(db, responder['public_id'], 'emergency_access_granted', 'sos_event', event_id, {'grant_id': grant['grant_id']})
    return grant


@router.get('/grants/{grant_id}/release')
async def release(grant_id: str, responder=Depends(require_responder), db=Depends(get_db)):
    try:
        return await IdentityService(db).release_for_emergency(grant_id, responder['public_id'])
    except ContractError as exc:
        raise HTTPException(403, str(exc)) from exc


@router.post('/grants/{grant_id}/revoke')
async def revoke_grant(grant_id: str, user=Depends(get_current_user), db=Depends(get_db)):
    if user.get('role') not in ('responder', 'admin'):
        raise HTTPException(403, 'Responder or admin role required')
    await IdentityService(db).contract.revoke_grant(grant_id, f"revoked_by:{user['public_id']}")
    return {'grant_id': grant_id, 'status': 'revoked'}


@ledger_router.get('/public-key')
async def public_key():
    return {'algorithm': 'Ed25519', 'public_key': ledger_public_key_b64(), 'hash': 'sha256(canonical_json(index,timestamp,prev_hash,tx))'}


@ledger_router.get('/blocks')
async def blocks(limit: int = 100, _: dict = Depends(require_admin), db=Depends(get_db)):
    limit = min(max(limit, 1), 500)
    return [b async for b in db.ledger_blocks.find({}, {'_id': 0}).sort('index', -1).limit(limit)]


@ledger_router.get('/verify')
async def verify(_: dict = Depends(require_admin), db=Depends(get_db)):
    return await Ledger(db).verify_chain()
