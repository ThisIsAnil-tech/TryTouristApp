import asyncio
import logging
from datetime import timedelta
from app.core.config import settings
from app.services.decision_engine import decide
from app.services.risk_service import RiskService
from app.services.communication_service import CommunicationService
from app.services.identity_service import IdentityService
from app.services.threshold_controller import DEFAULT_THRESHOLD
from app.utils.ids import new_id
from app.utils.geo import geocell
from app.utils.time import utcnow

ACTIVE_STATUSES = ['processing', 'delivered', 'partial']
AUTO_DEDUPE_WINDOW = timedelta(minutes=10)
logger = logging.getLogger(__name__)
_ledger_tasks: set[asyncio.Task] = set()


class SOSService:
    def __init__(self, db):
        self.db = db
        self.risk = RiskService(db)
        self.communication = CommunicationService(db)

    async def _existing(self, user_id: str, payload: dict) -> dict | None:
        if payload.get('client_event_id'):
            found = await self.db.sos_events.find_one({'user_id': user_id, 'client_event_id': payload['client_event_id']}, {'_id': 0})
            if found:
                return found
        if payload['trigger_source'] != 'manual':
            # Continuous detection must not open a new emergency for every window while one is already active.
            return await self.db.sos_events.find_one(
                {'user_id': user_id, 'trigger_source': {'$ne': 'manual'}, 'status': {'$in': ACTIVE_STATUSES}, 'created_at': {'$gte': utcnow() - AUTO_DEDUPE_WINDOW}},
                {'_id': 0}, sort=[('created_at', -1)])
        return None

    async def create(self, user: dict, payload: dict) -> dict:
        device = await self.db.devices.find_one({'user_id': user['public_id'], 'device_id_hash': payload['device_id_hash'], 'is_active': True})
        if not device:
            raise ValueError('Device is not registered to the authenticated user')
        existing = await self._existing(user['public_id'], payload)
        if existing:
            return {**existing, 'duplicate': True}
        if payload['trigger_source'] == 'manual':
            risk = {'score': 0.0, 'adaptive_audio_threshold': DEFAULT_THRESHOLD}
        else:
            risk = await self.risk.calculate(payload['lat'], payload['lon'])
        decision = decide(payload['trigger_source'], payload.get('distress_confidence'), payload.get('gps_anomaly', False), risk['score'], risk['adaptive_audio_threshold'])
        if not decision['trigger']:
            return {'event_id_public': '', 'status': 'rejected', 'risk_score': risk['score'], 'adaptive_threshold': risk['adaptive_audio_threshold'], 'created_at': utcnow(), 'reason': decision['reason']}
        event_id = new_id('SOS').upper()
        event = {
            'event_id_public': event_id, 'user_id': user['public_id'], 'device_id_hash': payload['device_id_hash'],
            'client_event_id': payload.get('client_event_id'),
            'trigger_source': payload['trigger_source'], 'distress_confidence': payload.get('distress_confidence'), 'gps_anomaly': payload.get('gps_anomaly', False),
            'gps_anomaly_reason': payload.get('gps_anomaly_reason'), 'detected_label': payload.get('detected_label'),
            'lat': payload['lat'], 'lon': payload['lon'],
            'geocell': geocell(payload['lat'], payload['lon']), 'risk_score': risk['score'], 'adaptive_threshold': risk['adaptive_audio_threshold'],
            'local_risk_score': payload.get('local_risk_score'),
            'delivered_via': payload.get('delivered_via', 'internet'), 'mesh_hops': payload.get('mesh_hops'),
            'origin_created_at': payload.get('origin_created_at'),
            'message': payload.get('message'), 'status': 'processing', 'created_at': utcnow(), 'decision_reason': decision['reason'],
        }
        await self.db.sos_events.insert_one(dict(event))
        ledger_block = await self._open_on_ledger(event_id, user['public_id'])
        await self.db.communication_attempts.insert_one({
            'attempt_id': new_id('cmp'), 'sos_event_id': event_id, 'channel': event['delivered_via'], 'direction': 'device_to_backend',
            'status': 'delivered', 'mesh_hops': event['mesh_hops'], 'created_at': utcnow()})
        notification = await self.notify(event)
        event.update({'status': notification['status'], 'communication_summary': notification, 'ledger_block': ledger_block})
        return event

    async def _open_on_ledger(self, event_id: str, user_id: str) -> int | None:
        contract = IdentityService(self.db).contract
        if settings.sos_ledger_mode != 'deferred':
            return (await contract.open_emergency(event_id, user_id))['index']

        async def write():
            try:
                await contract.open_emergency(event_id, user_id)
            except Exception:
                logger.exception('Deferred ledger write failed for %s', event_id)
        task = asyncio.create_task(write())
        _ledger_tasks.add(task)
        task.add_done_callback(_ledger_tasks.discard)
        return None

    async def notify(self, event: dict) -> dict:
        """Backend notification of emergency contacts: webhook first, SMS to contacts as fallback."""
        contacts = [x async for x in self.db.emergency_contacts.find({'user_id': event['user_id']}, {'_id': 0})]
        internet = await self.communication.attempt_internet(event)
        sms = await self.communication.attempt_sms(event, contacts) if internet['status'] != 'delivered' else {'status': 'skipped'}
        status = 'delivered' if 'delivered' in (internet['status'], sms.get('status')) else 'partial'
        summary = {'status': status, 'internet': internet, 'sms': sms, 'contacts': len(contacts)}
        await self.db.sos_events.update_one({'event_id_public': event['event_id_public']}, {'$set': {'status': status, 'communication_summary': summary}})
        return summary
