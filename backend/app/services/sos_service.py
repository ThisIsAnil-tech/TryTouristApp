from app.services.decision_engine import decide
from app.services.risk_service import RiskService
from app.services.communication_service import CommunicationService
from app.utils.ids import new_id
from app.utils.geo import geocell
from app.utils.time import utcnow

class SOSService:
    def __init__(self, db):
        self.db = db
        self.risk = RiskService(db)
        self.communication = CommunicationService(db)

    async def create(self, user: dict, payload: dict) -> dict:
        device = await self.db.devices.find_one({'user_id': user['public_id'], 'device_id_hash': payload['device_id_hash'], 'is_active': True})
        if not device:
            raise ValueError('Device is not registered to the authenticated user')
        if payload['trigger_source'] == 'manual':
            risk = {'score': 0.0, 'adaptive_audio_threshold': 0.65}
        else:
            try:
                risk = await self.risk.calculate(payload['lat'], payload['lon'])
            except Exception as exc:
                raise ValueError(f'Risk inputs unavailable for automatic emergency decision: {exc}') from exc
        decision = decide(payload['trigger_source'], payload.get('distress_confidence'), payload.get('gps_anomaly', False), risk['score'], risk['adaptive_audio_threshold'])
        if not decision['trigger']:
            return {'event_id_public': '', 'status': 'rejected', 'risk_score': risk['score'], 'adaptive_threshold': risk['adaptive_audio_threshold'], 'created_at': utcnow(), 'reason': decision['reason']}
        event_id = new_id('SOS').upper()
        event = {
            'event_id_public': event_id, 'user_id': user['public_id'], 'device_id_hash': payload['device_id_hash'],
            'trigger_source': payload['trigger_source'], 'distress_confidence': payload.get('distress_confidence'), 'gps_anomaly': payload.get('gps_anomaly', False),
            'gps_anomaly_reason': payload.get('gps_anomaly_reason'), 'lat': payload['lat'], 'lon': payload['lon'],
            'geocell': geocell(payload['lat'], payload['lon']), 'risk_score': risk['score'], 'adaptive_threshold': risk['adaptive_audio_threshold'],
            'message': payload.get('message'), 'status': 'processing', 'created_at': utcnow(), 'decision_reason': decision['reason'],
        }
        await self.db.sos_events.insert_one(event)
        contacts = [x async for x in self.db.emergency_contacts.find({'user_id': user['public_id']}, {'_id': 0})]
        internet = await self.communication.attempt_internet(event)
        if internet['status'] != 'delivered':
            sms = await self.communication.attempt_sms(event, contacts)
        else:
            sms = {'status': 'skipped'}
        if internet['status'] == 'delivered' or sms.get('status') == 'delivered':
            final = 'delivered'
        else:
            await self.communication.create_pending_mesh(event)
            final = 'partial'
        await self.db.sos_events.update_one({'event_id_public': event_id}, {'$set': {'status': final, 'communication_summary': {'internet': internet, 'sms': sms}}})
        event['status'] = final
        return event
