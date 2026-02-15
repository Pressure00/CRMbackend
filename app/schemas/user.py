"""
Схемы пользователя.

UserResponse — полные данные пользователя для ответа.
UserShort — краткие данные (для списков, выбора сотрудника).
UserUpdate — обновление профиля в настройках.
PasswordChange — смена пароля.
EmailChange — смена электронной почты.
"""

from pydantic import BaseModel, EmailStr, field_validator
from typing import Optional
from datetime import datetime


class UserResponse(BaseModel):
    """Полные данные пользователя"""
    id: int
    full_name: str
    email: str
    phone: str
    activity_type: str
    avatar_url: Optional[str] = None
    sound_enabled: bool = True
    is_active: bool = True
    created_at: datetime

    # Данные о фирме (заполняются в роутере)
    company_id: Optional[int] = None
    company_name: Optional[str] = None
    company_inn: Optional[str] = None
    role: Optional[str] = None

    class Config:
        from_attributes = True


class UserShort(BaseModel):
    """Краткие данные пользователя для списков"""
    id: int
    full_name: str
    phone: str
    avatar_url: Optional[str] = None
    role: Optional[str] = None
    activity_type: Optional[str] = None

    class Config:
        from_attributes = True


class UserUpdate(BaseModel):
    """Обновление имени и телефона"""
    full_name: Optional[str] = None
    phone: Optional[str] = None

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = v.strip()
            if len(v) < 2:
                raise ValueError("Имя должно содержать минимум 2 символа")
        return v


class PasswordChange(BaseModel):
    """Смена пароля"""
    old_password: str
    new_password: str

    @field_validator("new_password")
    @classmethod
    def validate_new_password(cls, v: str) -> str:
        if len(v) < 6:
            raise ValueError("Пароль должен содержать минимум 6 символов")
        return v


class EmailChange(BaseModel):
    """Смена электронной почты"""
    new_email: EmailStr
    confirmation_code: Optional[str] = None


class UserAdminView(BaseModel):
    """Данные пользователя для админа"""
    id: int
    full_name: str
    email: str
    phone: str
    activity_type: str
    avatar_url: Optional[str] = None
    is_active: bool
    created_at: datetime
    company_id: Optional[int] = None
    company_name: Optional[str] = None
    role: Optional[str] = None
    is_blocked: Optional[bool] = False
    telegram_chat_id: Optional[str] = None

    class Config:
        from_attributes = True


class AssignRoleRequest(BaseModel):
    """Назначение роли пользователю (админом)"""
    user_id: int
    role: str  # director, senior, employee

    @field_validator("role")
    @classmethod
    def validate_role(cls, v: str) -> str:
        if v not in ("director", "senior", "employee"):
            raise ValueError("Роль должна быть: director, senior или employee")
        return v


class AdminMessageRequest(BaseModel):
    """Сообщение от админа пользователю или фирме"""
    message: str

    @field_validator("message")
    @classmethod
    def validate_message(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 1:
            raise ValueError("Сообщение не может быть пустым")
        return v