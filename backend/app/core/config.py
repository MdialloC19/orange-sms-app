from pathlib import Path

from pydantic import Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=Path(__file__).resolve().parents[2] / '.env',
        case_sensitive=True,
        extra='ignore',
    )

    API_V1_STR: str = '/api/v1'
    PROJECT_NAME: str = 'Orange SMS API'
    VERSION: str = '0.1.0'
    SECRET_KEY: SecretStr = Field(min_length=32)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60, gt=0)
    BACKEND_CORS_ORIGINS: list[str] = ['http://localhost:5173']
    MONGODB_URL: SecretStr
    MONGODB_DB_NAME: str = 'sms_orange'
    ORANGE_CLIENT_ID: str = ''
    ORANGE_CLIENT_SECRET: SecretStr = SecretStr('')
    ORANGE_AUTH_URL: str = 'https://api.orange.com/oauth/v3/token'
    ORANGE_SMS_URL: str = 'https://api.orange.com/smsmessaging/v1/outbound'
    ORANGE_SENDER_ADDRESS: str = ''
    ORANGE_SENDER_NAME: str = ''


settings = Settings()
