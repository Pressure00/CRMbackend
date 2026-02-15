from pydantic_settings import BaseSettings
from typing import Optional


class Settings(BaseSettings):
    DATABASE_URL: str = "postgresql://postgres:password@localhost:5432/declarant_crm"

    SECRET_KEY: str = "change-me-in-production-very-secret-key"
    ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 1440

    TELEGRAM_BOT_TOKEN: str = ""
    ADMIN_TELEGRAM_CHAT_ID: str = ""
    
    # ─── НОВОЕ: управление ботом ───
    BOT_ENABLED: bool = True           # Включить/выключить бота
    BOT_MODE: str = "polling"          # polling или webhook
    BOT_WEBHOOK_URL: str = ""          # URL для вебхука

    UPLOAD_DIR: str = "uploads"
    MAX_FILE_SIZE_MB: int = 50

    APP_NAME: str = "Declarant CRM"
    DEBUG: bool = False
    FRONTEND_URL: str = "http://localhost:3000"
    PORT: int = 8000

    class Config:
        env_file = ".env"
        env_file_encoding = "utf-8"
        extra = "ignore"


settings = Settings()