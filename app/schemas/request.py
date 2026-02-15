"""
Схемы запросов.

RequestResponse — данные запроса.
RequestAction — действие по запросу (одобрить/отклонить).
MessageToAdmin — сообщение от директора/старшего к админу.
"""

from pydantic import BaseModel, field_validator
from typing import Optional, Dict, Any
from datetime import datetime


class RequestResponse(BaseModel):
    """Полные данные запроса"""
    id: int
    type: str
    status: str
    from_user_id: int
    from_user_name: Optional[str] = None
    from_company_id: Optional[int] = None
    from_company_name: Optional[str] = None
    to_user_id: Optional[int] = None
    to_user_name: Optional[str] = None
    to_company_id: Optional[int] = None
    to_company_name: Optional[str] = None
    data: Optional[Dict[str, Any]] = None
    note: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class RequestShort(BaseModel):
    """Краткие данные запроса для списка"""
    id: int
    type: str
    status: str
    from_user_name: Optional[str] = None
    from_company_name: Optional[str] = None
    note: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class RequestAction(BaseModel):
    """Действие по запросу"""
    action: str  # approve или reject
    note: Optional[str] = None

    @field_validator("action")
    @classmethod
    def validate_action(cls, v: str) -> str:
        if v not in ("approve", "reject"):
            raise ValueError("Действие должно быть 'approve' или 'reject'")
        return v


class MessageToAdmin(BaseModel):
    """Сообщение от директора/старшего к админу"""
    message: str

    @field_validator("message")
    @classmethod
    def validate_message(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 1:
            raise ValueError("Сообщение не может быть пустым")
        if len(v) > 2000:
            raise ValueError("Сообщение не должно превышать 2000 символов")
        return v


class RequestSearch(BaseModel):
    """Фильтры поиска запросов"""
    type: Optional[str] = None
    status: Optional[str] = None
    from_user_id: Optional[int] = None
    from_company_id: Optional[int] = None