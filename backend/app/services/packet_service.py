"""Signed emergency packets carried over SMS and the peer-to-peer mesh.

Wire format (mirrored in mobile/lib/features/communication/emergency_packet.dart):

    EG1|<client_event_id>|<user_id>|<device_id_hash>|<trigger>|<confidence>|<gps 0/1>|<lat>|<lon>|<unix_ts>|<label>|<sig>

<sig> is base64url (no padding) HMAC-SHA256 over everything before the final
'|', keyed with the per-device mesh key issued at device registration. The
packet is authenticated end to end, so relaying phones and gateways never need
the origin's credentials and cannot alter it.
"""
import base64
import hashlib
import hmac
import secrets
from datetime import datetime, timezone
from app.utils.time import utcnow

PREFIX = 'EG1'
MAX_AGE_SECONDS = 24 * 3600
TRIGGERS = {'manual', 'audio', 'gps', 'combined'}


class PacketError(ValueError):
    pass


def new_mesh_key() -> str:
    return base64.urlsafe_b64encode(secrets.token_bytes(32)).decode().rstrip('=')


def signature(mesh_key: str, body: str) -> str:
    key = base64.urlsafe_b64decode(mesh_key + '=' * (-len(mesh_key) % 4))
    return base64.urlsafe_b64encode(hmac.new(key, body.encode(), hashlib.sha256).digest()).decode().rstrip('=')


def parse(packet: str) -> tuple[dict, str, str]:
    packet = packet.strip()
    body, _, sig = packet.rpartition('|')
    parts = body.split('|')
    if len(parts) != 11 or parts[0] != PREFIX:
        raise PacketError('Malformed emergency packet')
    _, event_id, user_id, device, trigger, conf, gps, lat, lon, ts, label = parts
    if trigger not in TRIGGERS:
        raise PacketError('Unknown trigger')
    try:
        fields = {
            'client_event_id': event_id, 'user_id': user_id, 'device_id_hash': device, 'trigger_source': trigger,
            'distress_confidence': float(conf) if conf else None, 'gps_anomaly': gps == '1',
            'lat': float(lat), 'lon': float(lon), 'origin_ts': int(ts), 'detected_label': label or None,
        }
    except ValueError as exc:
        raise PacketError('Malformed packet field') from exc
    return fields, body, sig


async def verify(db, packet: str) -> tuple[dict, dict]:
    """Returns (origin user, SOS payload) for an authentic, fresh packet."""
    fields, body, sig = parse(packet)
    device = await db.devices.find_one({'user_id': fields['user_id'], 'device_id_hash': fields['device_id_hash'], 'is_active': True}, {'_id': 0})
    if not device or not device.get('mesh_key'):
        raise PacketError('Unknown origin device')
    if not hmac.compare_digest(signature(device['mesh_key'], body), sig):
        raise PacketError('Invalid packet signature')
    age = utcnow().timestamp() - fields['origin_ts']
    if age > MAX_AGE_SECONDS or age < -300:
        raise PacketError('Packet timestamp outside the accepted window')
    user = await db.users.find_one({'public_id': fields['user_id'], 'is_active': True}, {'_id': 0})
    if not user:
        raise PacketError('Origin user inactive')
    payload = {k: fields[k] for k in ('client_event_id', 'device_id_hash', 'trigger_source', 'distress_confidence', 'gps_anomaly', 'lat', 'lon', 'detected_label')}
    payload['origin_created_at'] = datetime.fromtimestamp(fields['origin_ts'], timezone.utc)
    payload['gps_anomaly_reason'] = 'abnormal_stoppage' if fields['gps_anomaly'] else None
    return user, payload
