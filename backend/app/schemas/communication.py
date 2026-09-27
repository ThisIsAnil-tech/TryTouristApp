from pydantic import BaseModel

class CommunicationRetryRequest(BaseModel):
    channel: str
