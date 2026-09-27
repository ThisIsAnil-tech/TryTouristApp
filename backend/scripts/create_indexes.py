import asyncio
from app.core.config import settings
from app.core.database import connect_to_databases, close_databases
async def main():
    await connect_to_databases(settings.mongodb_uri, settings.mongodb_db_name, settings.redis_connection_url)
    await close_databases()
    print('Indexes ensured')
if __name__=='__main__': asyncio.run(main())
