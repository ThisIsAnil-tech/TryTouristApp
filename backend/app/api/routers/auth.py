from fastapi import APIRouter, Depends, HTTPException, status
from fastapi.security import OAuth2PasswordRequestForm
from motor.motor_asyncio import AsyncIOMotorDatabase
from datetime import datetime, timedelta
import uuid

from app.core.database import get_db
from app.core.security import get_password_hash, verify_password, create_access_token
from app.core.config import settings
from app.models.user import UserInDB, SessionInDB
from app.schemas.user import UserCreate, UserResponse
from app.schemas.token import Token
from app.api.deps import get_current_active_user

router = APIRouter()

@router.post("/signup", response_model=UserResponse, status_code=status.HTTP_201_CREATED)
async def signup(user_in: UserCreate, db: AsyncIOMotorDatabase = Depends(get_db)):
    email_normalized = user_in.email.lower()
    existing_user = await db.users.find_one({"email_normalized": email_normalized})
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="A user with this email already exists."
        )
    
    user_id = str(uuid.uuid4())
    new_user = UserInDB(
        _id=user_id,
        email_normalized=email_normalized,
        password_hash=get_password_hash(user_in.password),
        full_name=user_in.full_name,
        phone_e164=user_in.phone_e164,
        role="tourist",
        created_at=datetime.utcnow(),
        updated_at=datetime.utcnow()
    )
    
    await db.users.insert_one(new_user.model_dump(by_alias=True))
    return UserResponse(**new_user.model_dump(by_alias=True))

@router.post("/login", response_model=Token)
async def login(
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncIOMotorDatabase = Depends(get_db)
):
    email_normalized = form_data.username.lower()
    user = await db.users.find_one({"email_normalized": email_normalized})
    
    if not user or not verify_password(form_data.password, user["password_hash"]):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Incorrect email or password",
            headers={"WWW-Authenticate": "Bearer"},
        )
    
    user_model = UserInDB(**user)
    if user_model.status != "active":
        raise HTTPException(status_code=400, detail="Inactive user")

    # Update last login
    await db.users.update_one({"_id": user_model.id}, {"$set": {"last_login_at": datetime.utcnow()}})

    # Create tokens
    access_token_expires = timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    access_token = create_access_token(
        subject=user_model.id, role=user_model.role, expires_delta=access_token_expires
    )
    refresh_token = create_access_token(
        subject=user_model.id, role=user_model.role, expires_delta=timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )

    # Store session (refresh token hash in DB)
    session_id = str(uuid.uuid4())
    session = SessionInDB(
        _id=session_id,
        user_id=user_model.id,
        refresh_token_hash=get_password_hash(refresh_token),
        created_at=datetime.utcnow(),
        expires_at=datetime.utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS)
    )
    await db.sessions.insert_one(session.model_dump(by_alias=True))

    return {
        "access_token": access_token,
        "refresh_token": refresh_token,
        "token_type": "bearer"
    }

@router.get("/me", response_model=UserResponse)
async def read_users_me(current_user: UserInDB = Depends(get_current_active_user)):
    return UserResponse(**current_user.dict(by_alias=True))
