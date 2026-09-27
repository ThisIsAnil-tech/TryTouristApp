from app.integrations.twilio import TwilioClient
from app.core.config import settings
from app.utils.ids import new_id
from app.utils.time import utcnow

class CommunicationService:
    def __init__(self, db):
        self.db = db
        self.twilio = TwilioClient()

    async def attempt_internet(self, event: dict) -> dict:
        if not settings.alert_webhook_url:
            return {'status': 'not_configured'}
        import httpx
        payload = {'event_id': event['event_id_public'], 'lat': event['lat'], 'lon': event['lon'], 'message': event.get('message')}
        try:
            async with httpx.AsyncClient(timeout=8) as client:
                response = await client.post(settings.alert_webhook_url, json=payload)
            status = 'delivered' if response.is_success else 'failed'
            await self.db.communication_attempts.insert_one({'attempt_id': new_id('cmp'), 'sos_event_id': event['event_id_public'], 'channel': 'internet', 'status': status, 'http_status': response.status_code, 'created_at': utcnow()})
            return {'status': status, 'http_status': response.status_code}
        except Exception as exc:
            await self.db.communication_attempts.insert_one({'attempt_id': new_id('cmp'), 'sos_event_id': event['event_id_public'], 'channel': 'internet', 'status': 'failed', 'error': str(exc)[:200], 'created_at': utcnow()})
            return {'status': 'failed', 'error': str(exc)[:200]}

    async def attempt_sms(self, event: dict, contacts: list[dict]) -> dict:
        delivered = 0
        failures = []
        body = f"EDGE GUARD SOS {event['event_id_public']} Location: {event['lat']:.6f},{event['lon']:.6f}. Risk {event['risk_score']:.1f}."
        for contact in contacts:
            try:
                sid = self.twilio.send_sms(contact['phone'], body)
                delivered += 1
                await self.db.communication_attempts.insert_one({'attempt_id': new_id('cmp'), 'sos_event_id': event['event_id_public'], 'channel': 'sms', 'status': 'delivered', 'provider_id': sid, 'created_at': utcnow()})
            except Exception as exc:
                failures.append(str(exc)[:200])
                await self.db.communication_attempts.insert_one({'attempt_id': new_id('cmp'), 'sos_event_id': event['event_id_public'], 'channel': 'sms', 'status': 'failed', 'error': str(exc)[:200], 'created_at': utcnow()})
        if delivered: return {'status': 'delivered', 'delivered': delivered, 'failures': failures}
        return {'status': 'failed' if contacts else 'not_configured', 'delivered': 0, 'failures': failures}

    async def create_pending_mesh(self, event: dict) -> dict:
        await self.db.communication_attempts.insert_one({'attempt_id': new_id('cmp'), 'sos_event_id': event['event_id_public'], 'channel': 'mesh', 'status': 'pending_gateway', 'created_at': utcnow()})
        return {'status': 'pending_gateway'}
