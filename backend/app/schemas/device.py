from pydantic import BaseModel, Field

class DeviceRegisterRequest(BaseModel):
    device_id_hash: str = Field(min_length=32, max_length=128)
    platform: str = Field(min_length=2, max_length=30)
    model: str = Field(min_length=1, max_length=100)
    app_version: str = Field(min_length=1, max_length=50)

class DeviceResponse(DeviceRegisterRequest):
    id: str
    is_active: bool
