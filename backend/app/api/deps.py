from fastapi import Depends, HTTPException, Request, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from app.core.security import decode_token
from app.core.database import state

bearer = HTTPBearer(auto_error=False)

async def get_db(request: Request):
    if state.db is None:
        raise HTTPException(status_code=503, detail='Database unavailable')
    return state.db

async def get_current_user(credentials: HTTPAuthorizationCredentials | None = Depends(bearer), db = Depends(get_db)):
    if credentials is None:
        raise HTTPException(status_code=status.HTTP_401_UNAUTHORIZED, detail='Authentication required')
    payload = decode_token(credentials.credentials, expected_type='access')
    user = await db.users.find_one({'public_id': payload['sub']}, {'_id': 0})
    if not user or not user.get('is_active', False):
        raise HTTPException(status_code=401, detail='User inactive or not found')
    return user

async def require_admin(user = Depends(get_current_user)):
    if user.get('role') != 'admin':
        raise HTTPException(status_code=403, detail='Admin role required')
    return user
