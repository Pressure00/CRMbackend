"""
Схемы клиентов (контрагентов).

ClientCreate — добавление клиента.
ClientUpdate — обновление клиента.
ClientResponse — ответ с данными клиента.
"""

from pydantic import BaseModel, field_validator
from typing import Optional, List
from datetime import datetime


class ClientCreate(BaseModel):
    """Добавление клиента"""
    company_name: str
    inn: Optional[str] = None
    director_name: Optional[str] = None
    access_type: str = "public"  # public или private
    note: Optional[str] = None
    granted_user_ids: Optional[List[int]] = []

    @field_validator("company_name")
    @classmethod
    def validate_company_name(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 1:
            raise ValueError("Название фирмы клиента не может быть пустым")
        return v

    @field_validator("access_type")
    @classmethod
    def validate_access_type(cls, v: str) -> str:
        if v not in ("public", "private"):
            raise ValueError("Тип доступа: public или private")
        return v


class ClientUpdate(BaseModel):
    """Обновление клиента"""
    company_name: Optional[str] = None
    inn: Optional[str] = None
    director_name: Optional[str] = None
    access_type: Optional[str] = None
    note: Optional[str] = None
    granted_user_ids: Optional[List[int]] = None


class ClientAccessResponse(BaseModel):
    """Ответ: доступ к клиенту"""
    id: int
    user_id: int
    user_name: Optional[str] = None

    class Config:
        from_attributes = True


class ClientResponse(BaseModel):
    """Полные данные клиента"""
    id: int
    company_name: str
    inn: Optional[str] = None
    director_name: Optional[str] = None
    access_type: str
    note: Optional[str] = None
    company_id: int
    user_id: int
    user_name: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    access_list: List[ClientAccessResponse] = []
    # Статистика связей
    declarations_count: int = 0
    certificates_count: int = 0
    documents_count: int = 0
    folders_count: int = 0
    tasks_count: int = 0

    class Config:
        from_attributes = True


class ClientShort(BaseModel):
    """Краткие данные клиента для списков и выбора"""
    id: int
    company_name: str
    inn: Optional[str] = None
    director_name: Optional[str] = None

    class Config:
        from_attributes = True


class ClientDetailActivity(BaseModel):
    """Действия связанные с клиентом (для отображения внизу)"""
    declarations: List[dict] = []
    certificates: List[dict] = []
    documents: List[dict] = []
    folders: List[dict] = []
    tasks: List[dict] = []


class ClientSearch(BaseModel):
    """Фильтры поиска клиентов"""
    company_name: Optional[str] = None
    inn: Optional[str] = None
    user_id: Optional[int] = None