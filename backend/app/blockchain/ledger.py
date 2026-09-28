"""Append-only, hash-linked, Ed25519-signed ledger (Blockchain Layer 122).

Each block carries exactly one transaction. A block's hash covers its index,
timestamp, previous hash and transaction, so altering any stored block breaks
every later link, and the node signature detects re-hashed forgeries made
without the signing key. This is a permissioned single-authority chain; the
public key is exposed so third parties can verify exported blocks.
"""
import asyncio
import base64
import hashlib
import json
import random
from pymongo.errors import DuplicateKeyError
from app.blockchain.keys import ledger_signing_key
from app.utils.time import utcnow

GENESIS_PREV = '0' * 64


def canonical(obj) -> bytes:
    return json.dumps(obj, sort_keys=True, separators=(',', ':'), ensure_ascii=False).encode()


def block_hash(index: int, timestamp: str, prev_hash: str, tx: dict) -> str:
    return hashlib.sha256(canonical({'index': index, 'timestamp': timestamp, 'prev_hash': prev_hash, 'tx': tx})).hexdigest()


def sign(digest_hex: str) -> str:
    return base64.b64encode(ledger_signing_key().sign(bytes.fromhex(digest_hex))).decode()


def verify_block(block: dict, prev_hash: str) -> str | None:
    """Returns an error string, or None when the block is valid."""
    if block['prev_hash'] != prev_hash:
        return 'broken_link'
    expected = block_hash(block['index'], block['timestamp'], block['prev_hash'], block['tx'])
    if expected != block['hash']:
        return 'hash_mismatch'
    try:
        ledger_signing_key().public_key().verify(base64.b64decode(block['signature']), bytes.fromhex(block['hash']))
    except Exception:
        return 'bad_signature'
    return None


_append_locks: dict = {}


def _append_lock() -> asyncio.Lock:
    """One lock per event loop (a Lock is bound to the loop it is first used on)."""
    loop = asyncio.get_running_loop()
    if loop not in _append_locks:
        _append_locks.clear()
        _append_locks[loop] = asyncio.Lock()
    return _append_locks[loop]


class Ledger:
    def __init__(self, db):
        self.col = db.ledger_blocks

    async def _head(self) -> dict | None:
        return await self.col.find_one({}, {'_id': 0}, sort=[('index', -1)])

    async def _insert(self, index: int, prev_hash: str, tx: dict) -> dict:
        timestamp = utcnow().isoformat()
        digest = block_hash(index, timestamp, prev_hash, tx)
        block = {'index': index, 'timestamp': timestamp, 'prev_hash': prev_hash, 'tx': tx, 'hash': digest, 'signature': sign(digest)}
        await self.col.insert_one(dict(block))
        return block

    async def append(self, tx_type: str, data: dict) -> dict:
        tx = json.loads(canonical({'type': tx_type, 'data': data}))  # only JSON primitives are hashed
        # Appends are serialised within this process; the unique index + retry handles other workers.
        async with _append_lock():
            for attempt in range(40):
                head = await self._head()
                try:
                    if head is None:
                        head = await self._insert(0, GENESIS_PREV, {'type': 'GENESIS', 'data': {}})
                    return await self._insert(head['index'] + 1, head['hash'], tx)
                except DuplicateKeyError:
                    # Another worker took this index; back off with jitter and re-read the head.
                    await asyncio.sleep(random.uniform(0, 0.005 * (attempt + 1)))
        raise RuntimeError('Ledger append contention')

    async def find(self, tx_type: str, **fields) -> list[dict]:
        query = {'tx.type': tx_type, **{f'tx.data.{k}': v for k, v in fields.items()}}
        return [b async for b in self.col.find(query, {'_id': 0}).sort('index', 1)]

    async def latest(self, tx_types: list[str], **fields) -> dict | None:
        query = {'tx.type': {'$in': tx_types}, **{f'tx.data.{k}': v for k, v in fields.items()}}
        return await self.col.find_one(query, {'_id': 0}, sort=[('index', -1)])

    async def verify_chain(self) -> dict:
        prev = GENESIS_PREV
        count = 0
        async for block in self.col.find({}, {'_id': 0}).sort('index', 1):
            if block['index'] != count:
                return {'valid': False, 'blocks': count, 'error': 'missing_block', 'at_index': count}
            error = verify_block(block, prev)
            if error:
                return {'valid': False, 'blocks': count, 'error': error, 'at_index': block['index']}
            prev = block['hash']
            count += 1
        return {'valid': True, 'blocks': count, 'head_hash': prev}
