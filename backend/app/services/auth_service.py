from datetime import datetime, timezone
from fastapi import HTTPException
from app.core.security import hash_password, verify_password, create_access_token, create_refresh_token, hash_token, decode_token
from app.core.config import settings
from app.utils.ids import new_id
from app.utils.time import utcnow

class AuthService:
    def __init__(self, db): self.db = db

    async def signup(self, name: str, email: str, password: str) -> dict:
        email = email.lower().strip()
        if await self.db.users.find_one({'email': email}):
            raise HTTPException(409, 'Email already registered')
        role = 'admin' if email in settings.admin_email_set else 'tourist'
        user = {
            'public_id': new_id('usr'), 'name': name.strip(), 'email': email,
            'password_hash': hash_password(password), 'role': role,
            'is_active': True, 'created_at': utcnow(), 'failed_login_count': 0,
        }
        await self.db.users.insert_one(user)
        return user

    async def login(self, email: str, password: str) -> dict:
        email = email.lower().strip()
        user = await self.db.users.find_one({'email': email})
        if not user or not user.get('is_active'):
            raise HTTPException(401, 'Invalid email or password')
        if user.get('locked_until') and user['locked_until'] > utcnow():
            raise HTTPException(423, 'Account temporarily locked')
        if not verify_password(password, user['password_hash']):
            failed = int(user.get('failed_login_count', 0)) + 1
            update = {'failed_login_count': failed}
            if failed >= 5:
                from datetime import timedelta
                update['locked_until'] = utcnow() + timedelta(minutes=10)
            await self.db.users.update_one({'_id': user['_id']}, {'$set': update})
            raise HTTPException(401, 'Invalid email or password')
        await self.db.users.update_one({'_id': user['_id']}, {'$set': {'failed_login_count': 0, 'locked_until': None}})
        access = create_access_token(user['public_id'], user['role'])
        refresh = create_refresh_token(user['public_id'], user['role'])
        await self.db.sessions.insert_one({
            'session_id': new_id('ses'), 'user_id': user['public_id'],
            'refresh_hash': hash_token(refresh), 'created_at': utcnow(), 'revoked_at': None,
        })
        return {'access_token': access, 'refresh_token': refresh, 'role': user['role']}

    async def refresh(self, refresh_token: str) -> dict:
        payload = decode_token(refresh_token, expected_type='refresh')
        session = await self.db.sessions.find_one({'user_id': payload['sub'], 'refresh_hash': hash_token(refresh_token), 'revoked_at': None})
        if not session:
            raise HTTPException(401, 'Refresh session invalid or revoked')
        user = await self.db.users.find_one({'public_id': payload['sub']})
        if not user or not user.get('is_active'):
            raise HTTPException(401, 'User inactive')
        access = create_access_token(user['public_id'], user['role'])
        return {'access_token': access, 'refresh_token': refresh_token, 'role': user['role']}

    async def logout(self, refresh_token: str) -> None:
        await self.db.sessions.update_many({'refresh_hash': hash_token(refresh_token)}, {'$set': {'revoked_at': utcnow()}})
