from fastapi import APIRouter, Depends, Request, Response, HTTPException
from app.api.deps import get_db, get_current_user
from app.core.config import settings
from app.core.rate_limit import enforce_rate_limit
from app.schemas.auth import SignupRequest, LoginRequest, RefreshRequest, TokenResponse
from app.schemas.user import UserResponse
from app.services.auth_service import AuthService

router = APIRouter(prefix='/auth', tags=['Authentication'])

@router.post('/signup', response_model=UserResponse)
async def signup(request: Request, payload: SignupRequest, db=Depends(get_db)):
    await enforce_rate_limit(request, 'signup', int(settings.signup_rate_limit.split('/')[0]), 60)
    user = await AuthService(db).signup(payload.name, payload.email, payload.password)
    return {'id': user['public_id'], 'name': user['name'], 'email': user['email'], 'role': user['role'], 'is_active': user['is_active']}

@router.post('/login', response_model=TokenResponse)
async def login(request: Request, response: Response, payload: LoginRequest, db=Depends(get_db)):
    await enforce_rate_limit(request, 'login', int(settings.login_rate_limit.split('/')[0]), 60)
    result = await AuthService(db).login(payload.email, payload.password)
    response.set_cookie('refresh_token', result['refresh_token'], httponly=True, secure=settings.cookie_secure, samesite='lax', max_age=settings.jwt_refresh_expire_days * 86400, path='/')
    return {'access_token': result['access_token'], 'refresh_token': result['refresh_token'], 'expires_in': settings.jwt_access_expire_minutes * 60, 'token_type': 'bearer'}

@router.post('/refresh', response_model=TokenResponse)
async def refresh(request: Request, response: Response, payload: RefreshRequest, db=Depends(get_db)):
    token = request.cookies.get('refresh_token') or payload.refresh_token
    if not token: raise HTTPException(401, 'Refresh token required')
    result = await AuthService(db).refresh(token)
    response.set_cookie('refresh_token', token, httponly=True, secure=settings.cookie_secure, samesite='lax', max_age=settings.jwt_refresh_expire_days * 86400, path='/')
    return {'access_token': result['access_token'], 'refresh_token': token, 'expires_in': settings.jwt_access_expire_minutes * 60, 'token_type': 'bearer'}

@router.post('/logout')
async def logout(request: Request, response: Response, payload: RefreshRequest, db=Depends(get_db)):
    token = request.cookies.get('refresh_token') or payload.refresh_token
    if token: await AuthService(db).logout(token)
    response.delete_cookie('refresh_token', path='/')
    return {'message': 'Logged out'}

@router.get('/me', response_model=UserResponse)
async def me(user=Depends(get_current_user)):
    return {'id': user['public_id'], 'name': user['name'], 'email': user['email'], 'role': user['role'], 'is_active': user['is_active']}
