from twilio.rest import Client
from twilio.request_validator import RequestValidator
from app.core.config import settings

class TwilioClient:
    def __init__(self):
        self.configured = bool(settings.twilio_account_sid and settings.twilio_auth_token and settings.twilio_from_number)
        self.client = Client(settings.twilio_account_sid, settings.twilio_auth_token) if self.configured else None
    def send_sms(self, to_number: str, body: str) -> str:
        if not self.client:
            raise RuntimeError('Twilio is not configured')
        message = self.client.messages.create(body=body, from_=settings.twilio_from_number, to=to_number)
        return message.sid
    def validate_signature(self, url: str, params: dict, signature: str) -> bool:
        if not settings.twilio_auth_token:
            return False
        return RequestValidator(settings.twilio_auth_token).validate(url, params, signature)
