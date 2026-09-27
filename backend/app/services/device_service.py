from app.utils.ids import new_id
from app.utils.time import utcnow

class DeviceService:
    def __init__(self, db): self.db = db
    async def register(self, user_id, payload):
        doc = {**payload, 'public_id': new_id('dev'), 'user_id': user_id, 'is_active': True, 'created_at': utcnow()}
        await self.db.devices.update_one({'user_id': user_id, 'device_id_hash': payload['device_id_hash']}, {'$set': doc}, upsert=True)
        return await self.db.devices.find_one({'user_id': user_id, 'device_id_hash': payload['device_id_hash']}, {'_id': 0})
    async def list(self, user_id): return [x async for x in self.db.devices.find({'user_id': user_id}, {'_id': 0}).sort('created_at', -1)]
    async def assert_owned(self, user_id, device_id_hash):
        return await self.db.devices.find_one({'user_id': user_id, 'device_id_hash': device_id_hash, 'is_active': True}, {'_id': 0})
