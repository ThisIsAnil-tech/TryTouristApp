from pydantic import BaseModel, Field


class EmergencyIdentity(BaseModel):
    full_name: str = Field(min_length=2, max_length=120)
    date_of_birth: str | None = Field(default=None, max_length=20)
    nationality: str | None = Field(default=None, max_length=60)
    passport_or_id_number: str | None = Field(default=None, max_length=60)
    blood_group: str | None = Field(default=None, max_length=10)
    allergies: str | None = Field(default=None, max_length=500)
    medical_conditions: str | None = Field(default=None, max_length=1000)
    medications: str | None = Field(default=None, max_length=1000)
    emergency_notes: str | None = Field(default=None, max_length=1000)
