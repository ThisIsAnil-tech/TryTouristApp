import asyncio, os
from app.core.database import connect_to_databases, close_databases
from app.core.config import settings
from app.core.security import hash_password
from app.utils.ids import new_id
from app.utils.time import utcnow

async def main():
    email=os.environ.get('SEED_ADMIN_EMAIL')
    password=os.environ.get('SEED_ADMIN_PASSWORD')
    name=os.environ.get('SEED_ADMIN_NAME','System Administrator')
    if not email or not password: raise SystemExit('Set SEED_ADMIN_EMAIL and SEED_ADMIN_PASSWORD')
    await connect_to_databases(settings.mongodb_uri, settings.mongodb_db_name, settings.redis_connection_url)
    await __import__('app.core.database', fromlist=['state']).state.db.users.update_one({'email':email.lower()}, {'$setOnInsert': {'public_id':new_id('usr'),'name':name,'email':email.lower(),'password_hash':hash_password(password),'role':'admin','is_active':True,'created_at':utcnow(),'failed_login_count':0}}, upsert=True)
    await close_databases()
    print('Admin seed complete')
if __name__=='__main__': asyncio.run(main())
