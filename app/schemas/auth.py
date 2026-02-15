"""
Схемы авторизации и регистрации.

RegisterRequest — данные для регистрации нового пользователя.
LoginRequest — данные для входа.
TokenResponse — ответ с JWT токеном.
CompanySetup — создание фирмы или вход в существующую.
AdminLoginRequest — вход для администратора.
ForgotPasswordRequest — запрос на сброс пароля.
"""

from pydantic import BaseModel, EmailStr, field_validator
from typing import Optional


class RegisterRequest(BaseModel):
    """Регистрация нового пользователя"""
    full_name: str
    email: EmailStr
    phone: str
    activity_type: str  # declarant или certification
    password: str

    @field_validator("full_name")
    @classmethod
    def validate_full_name(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Имя должно содержать минимум 2 символа")
        if len(v) > 255:
            raise ValueError("Имя не должно превышать 255 символов")
        return v

    @field_validator("phone")
    @classmethod
    def validate_phone(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 5:
            raise ValueError("Номер телефона слишком короткий")
        return v

    @field_validator("activity_type")
    @classmethod
    def validate_activity_type(cls, v: str) -> str:
        if v not in ("declarant", "certification"):
            raise ValueError("Тип деятельности должен быть 'declarant' или 'certification'")
        return v

    @field_validator("password")
    @classmethod
    def validate_password(cls, v: str) -> str:
        if len(v) < 6:
            raise ValueError("Пароль должен содержать минимум 6 символов")
        return v


class CompanySetupCreate(BaseModel):
    """Создание новой фирмы"""
    name: str
    inn: str

    @field_validator("inn")
    @classmethod
    def validate_inn(cls, v: str) -> str:
        v = v.strip()
        if len(v) != 9:
            raise ValueError("ИНН должен состоять из 9 цифр")
        if not v.isdigit():
            raise ValueError("ИНН должен содержать только цифры")
        return v

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 2:
            raise ValueError("Название фирмы должно содержать минимум 2 символа")
        return v


class CompanySetupJoin(BaseModel):
    """Вход в существующую фирму по ИНН"""
    inn: str

    @field_validator("inn")
    @classmethod
    def validate_inn(cls, v: str) -> str:
        v = v.strip()
        if len(v) != 9:
            raise ValueError("ИНН должен состоять из 9 цифр")
        if not v.isdigit():
            raise ValueError("ИНН должен содержать только цифры")
        return v


class LoginRequest(BaseModel):
    """Вход в аккаунт"""
    email: EmailStr
    password: str


class AdminLoginRequest(BaseModel):
    """Вход для администратора"""
    login: str
    password: str
    code: str  # Одноразовый код из Telegram


class TokenResponse(BaseModel):
    """Ответ с JWT токеном"""
    access_token: str
    token_type: str = "bearer"
    user_id: int
    is_admin: bool = False


class ForgotPasswordRequest(BaseModel):
    """Запрос на сброс пароля"""
    email: EmailStr


class CompanyLookupResponse(BaseModel):
    """Ответ при поиске фирмы по ИНН"""
    found: bool
    company_name: Optional[str] = None
    company_id: Optional[int] = None

    class Config:
        from_attributes = True


class RegisterResponse(BaseModel):
    """Ответ после регистрации"""
    message: str
    user_id: int
    needs_company_setup: bool = True