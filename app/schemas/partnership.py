"""
Схемы партнёрства (сотрудничающих компаний).

PartnershipRequest — запрос на сотрудничество.
PartnershipResponse — данные о партнёрстве.
"""

from pydantic import BaseModel, field_validator
from typing import Optional
from datetime import datetime


class PartnershipRequest(BaseModel):
    """Отправка запроса на сотрудничество"""
    target_inn: str
    note: Optional[str] = None

    @field_validator("target_inn")
    @classmethod
    def validate_inn(cls, v: str) -> str:
        v = v.strip()
        if len(v) != 9:
            raise ValueError("ИНН должен состоять из 9 цифр")
        if not v.isdigit():
            raise ValueError("ИНН должен содержать только цифры")
        return v


class PartnershipLookup(BaseModel):
    """Ответ при поиске фирмы для сотрудничества"""
    found: bool
    company_id: Optional[int] = None
    company_name: Optional[str] = None
    activity_type: Optional[str] = None


class PartnershipResponse(BaseModel):
    """Данные о партнёрстве"""
    id: int
    requester_company_id: int
    requester_company_name: Optional[str] = None
    requester_company_inn: Optional[str] = None
    target_company_id: int
    target_company_name: Optional[str] = None
    target_company_inn: Optional[str] = None
    status: str
    note: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class PartnershipAction(BaseModel):
    """Действие по запросу на сотрудничество"""
    action: str  # approve или reject

    @field_validator("action")
    @classmethod
    def validate_action(cls, v: str) -> str:
        if v not in ("approve", "reject"):
            raise ValueError("Действие: approve или reject")
        return v


class PartnerCompanyResponse(BaseModel):
    """Данные партнёрской компании для списка"""
    partnership_id: int
    company_id: int
    company_name: str
    company_inn: str
    activity_type: str
    created_at: datetime

    class Config:
        from_attributes = True