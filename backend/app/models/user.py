from datetime import datetime
from typing import Optional, List
from pydantic import BaseModel, EmailStr, Field

class MongoBaseModel(BaseModel):
    id: str = Field(alias="_id")

class UserInDB(MongoBaseModel):
    email_normalized: str
    phone_e164: Optional[str] = None
    password_hash: str
    full_name: str
    role: str = "tourist" # tourist, admin, responder
    status: str = "active" # active, suspended, pending
    emergency_contacts: List[str] = [] # list of contact_id references
    privacy_settings: dict = {}
    created_at: datetime
    updated_at: datetime
    last_login_at: Optional[datetime] = None
    failed_login_count: int = 0
    locked_until: Optional[datetime] = None

class SessionInDB(MongoBaseModel):
    user_id: str
    refresh_token_hash: str
    device_id_hash: Optional[str] = None
    user_agent_summary: Optional[str] = None
    ip_hash: Optional[str] = None
    created_at: datetime
    expires_at: datetime
    revoked_at: Optional[datetime] = None
