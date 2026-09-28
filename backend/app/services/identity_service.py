"""Identity Hash Generator (123) and Emergency Access Controller (125).

Personal/medical information is encrypted with a per-tourist data key
(AES-256-GCM) and kept in the `identity_vault` collection, separate from the
ledger. Only the SHA-256 hash of the ciphertext is recorded on the ledger.
The data key is wrapped with the server key-encryption key and is released to
a responder only when the smart contract authorises a grant. When the
emergency closes, grants are revoked and the record is re-encrypted under a
fresh data key, so a previously released key no longer opens the vault.
"""
import base64
import hashlib
import json
import os
from cryptography.hazmat.primitives.ciphers.aead import AESGCM
from app.blockchain.contract import EmergencyAccessContract, ContractError
from app.blockchain.keys import identity_master_key
from app.services.audit_service import audit
from app.utils.time import utcnow

b64 = lambda raw: base64.b64encode(raw).decode()
unb64 = base64.b64decode


def identity_hash(user_id: str, version: int, nonce: bytes, ciphertext: bytes) -> str:
    h = hashlib.sha256()
    for part in (user_id.encode(), str(version).encode(), nonce, ciphertext):
        h.update(len(part).to_bytes(4, 'big'))
        h.update(part)
    return h.hexdigest()


class IdentityService:
    def __init__(self, db):
        self.db = db
        self.contract = EmergencyAccessContract(db)

    def _seal(self, user_id: str, record: dict, version: int) -> dict:
        data_key = AESGCM.generate_key(bit_length=256)
        nonce = os.urandom(12)
        ciphertext = AESGCM(data_key).encrypt(nonce, json.dumps(record).encode(), user_id.encode())
        wrap_nonce = os.urandom(12)
        wrapped = AESGCM(identity_master_key()).encrypt(wrap_nonce, data_key, user_id.encode())
        return {
            'user_id': user_id, 'version': version, 'nonce': b64(nonce), 'ciphertext': b64(ciphertext),
            'wrapped_key': b64(wrapped), 'wrap_nonce': b64(wrap_nonce),
            'identity_hash': identity_hash(user_id, version, nonce, ciphertext), 'updated_at': utcnow(),
        }

    @staticmethod
    def _data_key(vault: dict) -> bytes:
        return AESGCM(identity_master_key()).decrypt(unb64(vault['wrap_nonce']), unb64(vault['wrapped_key']), vault['user_id'].encode())

    @staticmethod
    def _open(vault: dict, data_key: bytes) -> dict:
        return json.loads(AESGCM(data_key).decrypt(unb64(vault['nonce']), unb64(vault['ciphertext']), vault['user_id'].encode()))

    async def _store(self, user_id: str, record: dict) -> dict:
        current = await self.db.identity_vault.find_one({'user_id': user_id}, {'version': 1})
        vault = self._seal(user_id, record, (current or {}).get('version', 0) + 1)
        await self.db.identity_vault.replace_one({'user_id': user_id}, vault, upsert=True)
        block = await self.contract.register_identity(user_id, vault['identity_hash'], vault['version'])
        return {'identity_hash': vault['identity_hash'], 'version': vault['version'], 'block_index': block['index'], 'block_hash': block['hash']}

    async def upsert(self, user_id: str, record: dict) -> dict:
        return await self._store(user_id, record)

    async def get_own(self, user_id: str) -> dict | None:
        vault = await self.db.identity_vault.find_one({'user_id': user_id}, {'_id': 0})
        if not vault:
            return None
        return {'record': self._open(vault, self._data_key(vault)), 'identity_hash': vault['identity_hash'], 'version': vault['version'],
                'on_chain': await self.contract.current_identity_hash(user_id) == vault['identity_hash']}

    async def release_for_emergency(self, grant_id: str, responder_id: str) -> dict:
        grant = await self.contract.check_grant(grant_id, responder_id)
        vault = await self.db.identity_vault.find_one({'user_id': grant['user_id']}, {'_id': 0})
        if not vault:
            raise ContractError('Encrypted identity record missing')
        recomputed = identity_hash(vault['user_id'], vault['version'], unb64(vault['nonce']), unb64(vault['ciphertext']))
        on_chain = await self.contract.current_identity_hash(grant['user_id'])
        if recomputed != vault['identity_hash'] or recomputed != on_chain:
            await audit(self.db, responder_id, 'identity_integrity_failure', 'identity_vault', grant['user_id'], {'grant_id': grant_id})
            raise ContractError('Identity record failed ledger integrity verification')
        await audit(self.db, responder_id, 'emergency_identity_key_released', 'identity_vault', grant['user_id'], {'grant_id': grant_id, 'event_id': grant['event_id']})
        return {
            'grant_id': grant_id, 'event_id': grant['event_id'], 'expires_at': grant['expires_at'],
            'identity_hash': recomputed, 'integrity_verified': True, 'algorithm': 'AES-256-GCM',
            'decryption_key': b64(self._data_key(vault)), 'nonce': vault['nonce'], 'ciphertext': vault['ciphertext'],
            'associated_data': vault['user_id'],
        }

    async def close_emergency(self, event_id: str, closed_by: str) -> dict:
        user_id = await self.contract.emergency_owner(event_id)
        revoked = await self.contract.close_emergency(event_id, closed_by)
        rekeyed = None
        if user_id and revoked:
            vault = await self.db.identity_vault.find_one({'user_id': user_id}, {'_id': 0})
            if vault:
                rekeyed = await self._store(user_id, self._open(vault, self._data_key(vault)))
        return {'revoked_grants': revoked, 'rekeyed': rekeyed}
