from app.services.packet_service import new_mesh_key
from app.utils.ids import new_id
from app.utils.time import utcnow

class DeviceService:
    def __init__(self, db): self.db = db
    async def register(self, user_id, payload):
        existing = await self.db.devices.find_one({'user_id': user_id, 'device_id_hash': payload['device_id_hash']}, {'_id': 0})
        doc = {**payload, 'user_id': user_id, 'is_active': True, 'updated_at': utcnow()}
        on_insert = {'public_id': new_id('dev'), 'created_at': utcnow()}
        if not existing or not existing.get('mesh_key'):
            # Per-device key the phone uses to sign SMS/mesh packets it sends while offline.
            doc['mesh_key'] = new_mesh_key()
        await self.db.devices.update_one({'user_id': user_id, 'device_id_hash': payload['device_id_hash']}, {'$set': doc, '$setOnInsert': on_insert}, upsert=True)
        return await self.db.devices.find_one({'user_id': user_id, 'device_id_hash': payload['device_id_hash']}, {'_id': 0})
    async def list(self, user_id): return [x async for x in self.db.devices.find({'user_id': user_id}, {'_id': 0, 'mesh_key': 0}).sort('created_at', -1)]
    async def assert_owned(self, user_id, device_id_hash):
        return await self.db.devices.find_one({'user_id': user_id, 'device_id_hash': device_id_hash, 'is_active': True}, {'_id': 0})
