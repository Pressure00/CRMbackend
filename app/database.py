"""
Настройка базы данных и сессий SQLAlchemy.
Поддержка Railway (postgresql:// → postgresql+psycopg2://)
"""

from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker, declarative_base
from app.config import settings


def get_database_url() -> str:
    """
    Получить и нормализовать URL базы данных.
    
    Railway может давать URL в формате:
    - postgres://... (устаревший формат)
    - postgresql://...
    
    SQLAlchemy требует:
    - postgresql://... или postgresql+psycopg2://...
    """
    url = settings.DATABASE_URL
    
    # Railway иногда даёт postgres:// вместо postgresql://
    if url.startswith("postgres://"):
        url = url.replace("postgres://", "postgresql://", 1)
    
    return url


# Получаем нормализованный URL
DATABASE_URL = get_database_url()

# Создаём движок базы данных
engine = create_engine(
    DATABASE_URL,
    pool_pre_ping=True,
    pool_size=5,
    max_overflow=10,
    echo=False  # Убираем логи SQL в проде
)

# Фабрика сессий
SessionLocal = sessionmaker(
    autocommit=False,
    autoflush=False,
    bind=engine
)

# Базовый класс для моделей
Base = declarative_base()


def get_db():
    """
    Генератор сессии базы данных.
    Используется как зависимость FastAPI.
    """
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()