from app.utils.time import utcnow
from app.utils.ids import new_id

async def audit(db, actor_user_id: str | None, action: str, resource: str, resource_id: str | None = None, metadata: dict | None = None):
    await db.audit_logs.insert_one({'audit_id': new_id('audit'), 'actor_user_id': actor_user_id, 'action': action, 'resource': resource, 'resource_id': resource_id, 'metadata': metadata or {}, 'created_at': utcnow()})
