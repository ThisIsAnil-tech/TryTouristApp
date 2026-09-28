from fastapi import APIRouter, Depends, Header, HTTPException
from pydantic import BaseModel, Field
from app.api.deps import get_db, get_current_user, require_admin
from app.integrations.mesh_gateway import verify_gateway_secret
from app.services import packet_service
from app.services.sos_service import SOSService
from app.utils.time import utcnow
router = APIRouter(prefix='/mesh', tags=['Mesh'])


class MeshRelay(BaseModel):
    packet: str = Field(min_length=20, max_length=600)
    hops: int = Field(ge=0, le=32)
    path: list[str] = Field(default_factory=list, max_length=33)


async def deliver_packet(db, body: MeshRelay, gateway: str) -> dict:
    try:
        user, payload = await packet_service.verify(db, body.packet)
    except packet_service.PacketError as exc:
        await db.mesh_messages.insert_one({'message_id': f'rejected-{utcnow().timestamp()}', 'status': 'rejected', 'reason': str(exc), 'gateway': gateway, 'received_at': utcnow()})
        raise HTTPException(422, str(exc)) from exc
    message_id = payload['client_event_id']
    if await db.mesh_messages.find_one({'message_id': message_id}):
        existing = await db.sos_events.find_one({'user_id': user['public_id'], 'client_event_id': message_id}, {'_id': 0, 'event_id_public': 1, 'status': 1})
        return {'message_id': message_id, 'status': 'duplicate', 'event': existing}
    await db.mesh_messages.insert_one({'message_id': message_id, 'status': 'received', 'origin_user_id': user['public_id'], 'origin_device_id_hash': payload['device_id_hash'],
                                       'gateway': gateway, 'hops': body.hops, 'path': body.path, 'received_at': utcnow()})
    event = await SOSService(db).create(user, {**payload, 'delivered_via': 'mesh', 'mesh_hops': body.hops})
    await db.mesh_messages.update_one({'message_id': message_id}, {'$set': {'status': 'delivered' if event.get('event_id_public') else 'rejected', 'event_id_public': event.get('event_id_public')}})
    return {'message_id': message_id, 'status': 'delivered', 'event_id_public': event.get('event_id_public'), 'event_status': event.get('status')}


@router.post('/relay/device')
async def relay_from_gateway_phone(body: MeshRelay, gateway=Depends(get_current_user), db=Depends(get_db)):
    """A phone with connectivity forwards a packet it received over the peer-to-peer mesh."""
    return await deliver_packet(db, body, f"user:{gateway['public_id']}")


@router.post('/relay')
async def relay(body: MeshRelay, x_mesh_gateway_secret: str | None = Header(default=None), db=Depends(get_db)):
    """Fixed hardware gateway (e.g. a LoRa/BLE base station) authenticated with the shared secret."""
    if not x_mesh_gateway_secret or not verify_gateway_secret(x_mesh_gateway_secret):
        raise HTTPException(401, 'Invalid mesh gateway credential')
    return await deliver_packet(db, body, 'hardware_gateway')


@router.get('/admin')
async def admin_mesh(_: dict = Depends(require_admin), db=Depends(get_db)):
    return [x async for x in db.mesh_messages.find({}, {'_id':0}).sort('received_at', -1).limit(200)]
