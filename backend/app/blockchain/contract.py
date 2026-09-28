"""Emergency access smart contract (Smart Contract 124).

Every rule is evaluated against ledger transactions only, and every state
change is itself a ledger transaction, so access history cannot be rewritten
without invalidating the chain.

Transactions:
  IDENTITY_REGISTERED  {user_id, identity_hash, version}
  EMERGENCY_OPENED     {event_id, user_id}
  EMERGENCY_CLOSED     {event_id, user_id, closed_by}
  RESPONDER_VERIFIED   {user_id, verified_by}
  RESPONDER_REVOKED    {user_id, revoked_by}
  ACCESS_GRANTED       {grant_id, event_id, user_id, responder_id, expires_at, identity_hash}
  ACCESS_REVOKED       {grant_id, event_id, reason}
"""
from datetime import datetime, timedelta
from app.blockchain.ledger import Ledger
from app.core.config import settings
from app.utils.ids import new_id
from app.utils.time import utcnow


class ContractError(Exception):
    pass


class EmergencyAccessContract:
    def __init__(self, db):
        self.ledger = Ledger(db)

    # ---- identity -------------------------------------------------------
    async def register_identity(self, user_id: str, identity_hash: str, version: int) -> dict:
        return await self.ledger.append('IDENTITY_REGISTERED', {'user_id': user_id, 'identity_hash': identity_hash, 'version': version})

    async def current_identity_hash(self, user_id: str) -> str | None:
        block = await self.ledger.latest(['IDENTITY_REGISTERED'], user_id=user_id)
        return block['tx']['data']['identity_hash'] if block else None

    # ---- emergencies ----------------------------------------------------
    async def open_emergency(self, event_id: str, user_id: str) -> dict:
        if await self.ledger.find('EMERGENCY_OPENED', event_id=event_id):
            raise ContractError('Emergency already opened')
        return await self.ledger.append('EMERGENCY_OPENED', {'event_id': event_id, 'user_id': user_id})

    async def emergency_owner(self, event_id: str) -> str | None:
        """Returns the tourist's user id while the emergency is active, else None."""
        opened = await self.ledger.find('EMERGENCY_OPENED', event_id=event_id)
        if not opened or await self.ledger.find('EMERGENCY_CLOSED', event_id=event_id):
            return None
        return opened[0]['tx']['data']['user_id']

    async def close_emergency(self, event_id: str, closed_by: str) -> list[str]:
        """Closes the emergency and revokes every grant issued for it. Returns revoked grant ids."""
        user_id = await self.emergency_owner(event_id)
        if user_id is None:
            return []
        await self.ledger.append('EMERGENCY_CLOSED', {'event_id': event_id, 'user_id': user_id, 'closed_by': closed_by})
        revoked = []
        for grant in await self.ledger.find('ACCESS_GRANTED', event_id=event_id):
            grant_id = grant['tx']['data']['grant_id']
            if not await self.ledger.find('ACCESS_REVOKED', grant_id=grant_id):
                await self.ledger.append('ACCESS_REVOKED', {'grant_id': grant_id, 'event_id': event_id, 'reason': 'emergency_closed'})
                revoked.append(grant_id)
        return revoked

    # ---- responders -----------------------------------------------------
    async def verify_responder(self, user_id: str, verified_by: str) -> dict:
        return await self.ledger.append('RESPONDER_VERIFIED', {'user_id': user_id, 'verified_by': verified_by})

    async def revoke_responder(self, user_id: str, revoked_by: str) -> dict:
        return await self.ledger.append('RESPONDER_REVOKED', {'user_id': user_id, 'revoked_by': revoked_by})

    async def responder_verified(self, user_id: str) -> bool:
        block = await self.ledger.latest(['RESPONDER_VERIFIED', 'RESPONDER_REVOKED'], user_id=user_id)
        return bool(block and block['tx']['type'] == 'RESPONDER_VERIFIED')

    # ---- access grants --------------------------------------------------
    async def request_access(self, event_id: str, responder_id: str) -> dict:
        user_id = await self.emergency_owner(event_id)
        if user_id is None:
            raise ContractError('No active emergency for this event')
        if not await self.responder_verified(responder_id):
            raise ContractError('Requester is not a verified emergency responder')
        identity_hash = await self.current_identity_hash(user_id)
        if identity_hash is None:
            raise ContractError('Tourist has no registered emergency identity')
        expires_at = (utcnow() + timedelta(minutes=settings.emergency_access_ttl_minutes)).isoformat()
        block = await self.ledger.append('ACCESS_GRANTED', {
            'grant_id': new_id('grant'), 'event_id': event_id, 'user_id': user_id,
            'responder_id': responder_id, 'expires_at': expires_at, 'identity_hash': identity_hash,
        })
        return block['tx']['data']

    async def check_grant(self, grant_id: str, responder_id: str) -> dict:
        """Returns the grant if it authorises key release right now; raises otherwise."""
        granted = await self.ledger.find('ACCESS_GRANTED', grant_id=grant_id)
        if not granted:
            raise ContractError('Unknown grant')
        grant = granted[0]['tx']['data']
        if grant['responder_id'] != responder_id:
            raise ContractError('Grant belongs to another responder')
        if await self.ledger.find('ACCESS_REVOKED', grant_id=grant_id):
            raise ContractError('Grant revoked')
        if datetime.fromisoformat(grant['expires_at']) <= utcnow():
            await self.ledger.append('ACCESS_REVOKED', {'grant_id': grant_id, 'event_id': grant['event_id'], 'reason': 'expired'})
            raise ContractError('Grant expired')
        if await self.emergency_owner(grant['event_id']) is None:
            raise ContractError('Emergency is no longer active')
        if not await self.responder_verified(responder_id):
            raise ContractError('Responder verification revoked')
        return grant

    async def revoke_grant(self, grant_id: str, reason: str) -> None:
        granted = await self.ledger.find('ACCESS_GRANTED', grant_id=grant_id)
        if granted and not await self.ledger.find('ACCESS_REVOKED', grant_id=grant_id):
            await self.ledger.append('ACCESS_REVOKED', {'grant_id': grant_id, 'event_id': granted[0]['tx']['data']['event_id'], 'reason': reason})
