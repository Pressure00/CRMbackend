"""
Схемы компании.

CompanyResponse — полные данные фирмы.
CompanyShort — краткие данные для списков.
CompanyMemberResponse — данные о сотруднике фирмы.
"""

from pydantic import BaseModel
from typing import Optional, List
from datetime import datetime


class CompanyResponse(BaseModel):
    """Полные данные фирмы"""
    id: int
    name: str
    inn: str
    activity_type: str
    is_active: bool
    is_blocked: bool
    created_at: datetime
    members_count: Optional[int] = 0
    director_name: Optional[str] = None

    class Config:
        from_attributes = True


class CompanyShort(BaseModel):
    """Краткие данные фирмы для списков"""
    id: int
    name: str
    inn: str
    activity_type: str
    is_active: bool

    class Config:
        from_attributes = True


class CompanyMemberResponse(BaseModel):
    """Данные сотрудника фирмы"""
    id: int
    user_id: int
    company_id: int
    role: str
    is_active: bool
    is_blocked: bool
    joined_at: datetime

    # Данные пользователя
    full_name: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    avatar_url: Optional[str] = None
    activity_type: Optional[str] = None

    class Config:
        from_attributes = True


class CompanyWithMembers(BaseModel):
    """Фирма со списком сотрудников"""
    company: CompanyResponse
    members: List[CompanyMemberResponse] = []


class TransferDataRequest(BaseModel):
    """
    Запрос на перенос данных удалённого сотрудника.
    При удалении коллеги директор выбирает кому передать данные.
    """
    target_user_id: int


class CompanyAdminView(BaseModel):
    """Данные фирмы для админа"""
    id: int
    name: str
    inn: str
    activity_type: str
    is_active: bool
    is_blocked: bool
    created_at: datetime
    members_count: int = 0
    director_name: Optional[str] = None
    director_phone: Optional[str] = None

    class Config:
        from_attributes = True