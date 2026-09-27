from pydantic import BaseModel, EmailStr, Field
from typing import Optional, List
from datetime import datetime

class UserCreate(BaseModel):
    email: EmailStr
    password: str = Field(..., min_length=8)
    full_name: str
    phone_e164: Optional[str] = None

class UserResponse(BaseModel):
    id: str
    email_normalized: str
    full_name: str
    role: str
    status: str
    created_at: datetime
    
    class Config:
        populate_by_name = True

class ErrorDetail(BaseModel):
    code: str
    message: str
    request_id: str
    details: List[str] = []

class ErrorResponse(BaseModel):
    error: ErrorDetail
