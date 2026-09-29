from functools import lru_cache
from urllib.parse import quote
from pydantic_settings import BaseSettings, SettingsConfigDict

class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file='.env', extra='ignore', case_sensitive=False)
    app_name: str = 'Edge Guard API'
    app_env: str = 'development'
    api_prefix: str = '/api/v1'
    mongodb_uri: str
    mongodb_db_name: str = 'edge_guard'
    redis_url: str = 'redis://redis:6379/0'
    redis_host: str = ''
    redis_port: int = 6379
    redis_username: str = ''
    redis_password: str = ''
    redis_tls: bool = False
    redis_db: int = 0
    jwt_secret_key: str
    jwt_access_expire_minutes: int = 15
    jwt_refresh_expire_days: int = 30
    cookie_secure: bool = False
    cors_allowed_origins: str = 'http://localhost:5173'
    admin_emails: str = ''
    openweather_api_key: str = ''
    openweather_base_url: str = 'https://api.openweathermap.org/data/2.5/weather'
    news_api_key: str = ''
    news_api_base_url: str = 'https://newsapi.org/v2/everything'
    twilio_account_sid: str = ''
    twilio_auth_token: str = ''
    twilio_from_number: str = ''
    twilio_validate_signature: bool = False
    # Number tourist phones text their signed SOS packet to when offline. An Android phone running Edge Guard
    # in SMS-gateway mode (free, domestic SMS) or a Twilio number; falls back to TWILIO_FROM_NUMBER.
    sms_gateway_number: str = ''
    alert_webhook_url: str = ''
    mesh_gateway_shared_secret: str
    # Blockchain identity layer. Base64 32-byte keys; development derives them from JWT_SECRET_KEY when unset.
    identity_master_key: str = ''
    ledger_signing_key: str = ''
    emergency_access_ttl_minutes: int = 60
    # 'inline': POST /sos writes the EMERGENCY_OPENED audit-ledger block before answering (default).
    # 'deferred': the block is written right after the response, keeping it off the alert latency path.
    sos_ledger_mode: str = 'inline'
    # Background refresh of the Risk Score Database for zones with recent activity.
    risk_refresh_enabled: bool = True
    risk_refresh_interval_seconds: int = 900
    login_rate_limit: str = '5/minute'
    signup_rate_limit: str = '3/minute'
    sos_rate_limit: str = '10/minute'

    @property
    def cors_origins(self) -> list[str]:
        return [x.strip() for x in self.cors_allowed_origins.split(',') if x.strip()]

    @property
    def admin_email_set(self) -> set[str]:
        return {x.strip().lower() for x in self.admin_emails.split(',') if x.strip()}

    @property
    def redis_connection_url(self) -> str:
        if not self.redis_host:
            return self.redis_url

        scheme = 'rediss' if self.redis_tls else 'redis'
        if self.redis_password:
            username = quote(self.redis_username, safe='')
            password = quote(self.redis_password, safe='')
            auth = f'{username}:{password}@' if username else f':{password}@'
        else:
            auth = ''
        return f'{scheme}://{auth}{self.redis_host}:{self.redis_port}/{self.redis_db}'

@lru_cache
def get_settings() -> Settings:
    return Settings()

settings = get_settings()
