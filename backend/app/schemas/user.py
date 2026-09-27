from pydantic import BaseModel, EmailStr, Field

class UserResponse(BaseModel):
    id: str
    name: str
    email: EmailStr
    role: str
    is_active: bool

class EmergencyContactCreate(BaseModel):
    name: str = Field(min_length=2, max_length=100)
    phone: str = Field(min_length=7, max_length=30)
    relationship: str = Field(min_length=2, max_length=50)

class EmergencyContactResponse(EmergencyContactCreate):
    id: str
