from pydantic_settings import BaseSettings, SettingsConfigDict
from typing import List

class Settings(BaseSettings):
    APP_ENV: str = "development"
    APP_NAME: str = "TouristSafetyAPI"
    APP_VERSION: str = "1.0.0"
    API_PREFIX: str = "/api/v1"
    
    MONGODB_URI: str
    MONGODB_DB_NAME: str
    REDIS_URL: str
    
    JWT_SECRET_KEY: str
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7
    
    PASSWORD_HASH_MEMORY_COST: int = 65536
    PASSWORD_HASH_TIME_COST: int = 3
    PASSWORD_HASH_PARALLELISM: int = 4
    
    CORS_ALLOWED_ORIGINS: str
    ADMIN_EMAILS_OR_BOOTSTRAP_SECRET: str
    
    OPENWEATHER_API_KEY: str = ""
    OPENWEATHER_BASE_URL: str = ""
    OPENWEATHER_DAILY_BUDGET: int = 1000
    
    NEWS_API_KEY: str = ""
    NEWS_API_BASE_URL: str = ""
    NEWS_API_DAILY_BUDGET: int = 100
    
    TWILIO_ACCOUNT_SID: str = ""
    TWILIO_AUTH_TOKEN: str = ""
    TWILIO_FROM_NUMBER: str = ""
    TWILIO_STATUS_CALLBACK_URL: str = ""
    TWILIO_VALIDATE_SIGNATURE: bool = True
    
    MESH_GATEWAY_SHARED_SECRET: str = ""
    
    MAX_PAGE_SIZE: int = 100
    LOGIN_RATE_LIMIT: str = "5/minute"
    SIGNUP_RATE_LIMIT: str = "3/minute"
    SOS_RATE_LIMIT: str = "10/minute"
    LOG_LEVEL: str = "INFO"

    @property
    def cors_origins_list(self) -> List[str]:
        return [origin.strip() for origin in self.CORS_ALLOWED_ORIGINS.split(",") if origin.strip()]

    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

settings = Settings()
