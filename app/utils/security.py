"""
Утилиты безопасности: хеширование паролей, генерация/проверка JWT токенов,
генерация кодов для админа.
"""

from datetime import datetime, timedelta
from typing import Optional
import secrets
import string

from jose import JWTError, jwt
from passlib.context import CryptContext

from app.config import settings


# ─── Контекст хеширования паролей ───
pwd_context = CryptContext(schemes=["bcrypt"], deprecated="auto")


def hash_password(password: str) -> str:
    """Хешировать пароль"""
    return pwd_context.hash(password)


def verify_password(plain_password: str, hashed_password: str) -> bool:
    """Проверить пароль против хеша"""
    return pwd_context.verify(plain_password, hashed_password)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    """
    Создать JWT токен.
    
    Args:
        data: Данные для кодирования (обычно {"sub": user_id})
        expires_delta: Время жизни токена
    
    Returns:
        Закодированный JWT токен
    """
    to_encode = data.copy()

    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(
            minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES
        )

    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(
        to_encode,
        settings.SECRET_KEY,
        algorithm=settings.ALGORITHM
    )
    return encoded_jwt


def decode_access_token(token: str) -> Optional[dict]:
    """
    Декодировать JWT токен.
    
    Returns:
        Декодированные данные или None при ошибке
    """
    try:
        payload = jwt.decode(
            token,
            settings.SECRET_KEY,
            algorithms=[settings.ALGORITHM]
        )
        return payload
    except JWTError:
        return None


def generate_admin_code(length: int = 8) -> str:
    """
    Генерация одноразового кода для админа.
    Код обновляется каждые 24 часа.
    
    Args:
        length: Длина кода
    
    Returns:
        Сгенерированный код
    """
    characters = string.ascii_uppercase + string.digits
    code = ''.join(secrets.choice(characters) for _ in range(length))
    return code


def generate_random_filename(original_filename: str) -> str:
    """
    Генерация случайного имени файла с сохранением расширения.
    
    Args:
        original_filename: Оригинальное имя файла
    
    Returns:
        Новое уникальное имя файла
    """
    ext = original_filename.rsplit(".", 1)[-1] if "." in original_filename else ""
    random_name = secrets.token_hex(16)
    return f"{random_name}.{ext}" if ext else random_name