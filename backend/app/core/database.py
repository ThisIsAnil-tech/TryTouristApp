from motor.motor_asyncio import AsyncIOMotorClient, AsyncIOMotorDatabase
from redis.asyncio import Redis

class DatabaseState:
    mongo_client: AsyncIOMotorClient | None = None
    db: AsyncIOMotorDatabase | None = None
    redis: Redis | None = None

state = DatabaseState()

async def connect_to_databases(mongodb_uri: str, db_name: str, redis_url: str) -> None:
    state.mongo_client = AsyncIOMotorClient(mongodb_uri, serverSelectionTimeoutMS=5000, tz_aware=True)
    await state.mongo_client.admin.command('ping')
    state.db = state.mongo_client[db_name]
    state.redis = Redis.from_url(redis_url, decode_responses=True)
    await state.redis.ping()
    await ensure_indexes()

async def close_databases() -> None:
    if state.redis is not None:
        await state.redis.aclose()
        state.redis = None
    if state.mongo_client is not None:
        state.mongo_client.close()
        state.mongo_client = None
        state.db = None

async def ensure_indexes() -> None:
    if state.db is None:
        return
    await state.db.users.create_index('email', unique=True)
    await state.db.users.create_index(
        'phone',
        unique=True,
        name='phone_nonempty_unique',
        partialFilterExpression={'phone': {'$type': 'string'}},
    )
    user_indexes = await state.db.users.index_information()
    if 'phone_1' in user_indexes:
        await state.db.users.drop_index('phone_1')
    await state.db.sessions.create_index('user_id')
    await state.db.sessions.create_index('revoked_at')
    await state.db.devices.create_index([('user_id', 1), ('device_id_hash', 1)], unique=True)
    await state.db.location_events.create_index([('user_id', 1), ('recorded_at', -1)])
    await state.db.location_events.create_index([('lat', 1), ('lon', 1), ('recorded_at', -1)])
    await state.db.risk_snapshots.create_index([('geocell', 1), ('created_at', -1)])
    await state.db.incident_history.create_index('geocell')
    await state.db.incident_history.create_index('source_id', unique=True)
    await state.db.sos_events.create_index([('user_id', 1), ('created_at', -1)])
    await state.db.sos_events.create_index(
        'event_id_public',
        unique=True,
        partialFilterExpression={'event_id_public': {'$type': 'string'}},
    )
    await state.db.sos_events.create_index(
        [('user_id', 1), ('client_event_id', 1)],
        unique=True,
        name='client_event_unique',
        partialFilterExpression={'client_event_id': {'$type': 'string'}},
    )
    await state.db.communication_attempts.create_index([('sos_event_id', 1), ('created_at', -1)])
    await state.db.mesh_messages.create_index('message_id', unique=True)
    await state.db.experiment_runs.create_index([('experiment_no', 1), ('started_at', -1)])
    await state.db.experiment_records.create_index([('experiment_no', 1), ('run_id', 1)])
    await state.db.audit_logs.create_index([('created_at', -1)])
    await state.db.ledger_blocks.create_index('index', unique=True)
    await state.db.ledger_blocks.create_index([('tx.type', 1), ('tx.data.event_id', 1)])
    await state.db.ledger_blocks.create_index([('tx.type', 1), ('tx.data.user_id', 1)])
    await state.db.ledger_blocks.create_index([('tx.type', 1), ('tx.data.grant_id', 1)])
    await state.db.identity_vault.create_index('user_id', unique=True)
    await state.db.mesh_messages.create_index([('origin_device_id_hash', 1), ('received_at', -1)])
