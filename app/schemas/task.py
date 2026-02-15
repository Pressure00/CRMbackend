"""
Схемы задач.

TaskCreate — создание задачи.
TaskUpdate — обновление задачи.
TaskResponse — ответ с данными задачи.
TaskSearch — фильтры поиска.
"""

from pydantic import BaseModel, field_validator
from typing import Optional, List
from datetime import date, datetime


class TaskCreate(BaseModel):
    """Создание задачи"""
    target_company_id: int
    target_user_id: int
    title: str
    note: Optional[str] = None
    priority: str = "normal"
    status: str = "new"
    deadline: date
    attachment_document_ids: Optional[List[int]] = []
    attachment_folder_ids: Optional[List[int]] = []
    attachment_declaration_ids: Optional[List[int]] = []
    attachment_certificate_ids: Optional[List[int]] = []

    @field_validator("title")
    @classmethod
    def validate_title(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 1:
            raise ValueError("Название задачи не может быть пустым")
        if len(v) > 500:
            raise ValueError("Название задачи не должно превышать 500 символов")
        return v

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, v: str) -> str:
        if v not in ("urgent", "high", "normal"):
            raise ValueError("Приоритет: urgent, high или normal")
        return v

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        valid = ["new", "in_progress", "waiting", "on_review",
                 "completed", "cancelled", "frozen"]
        if v not in valid:
            raise ValueError(f"Статус: {', '.join(valid)}")
        return v


class TaskUpdate(BaseModel):
    """Обновление задачи"""
    title: Optional[str] = None
    note: Optional[str] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    deadline: Optional[date] = None
    attachment_document_ids: Optional[List[int]] = None
    attachment_folder_ids: Optional[List[int]] = None
    attachment_declaration_ids: Optional[List[int]] = None
    attachment_certificate_ids: Optional[List[int]] = None

    @field_validator("priority")
    @classmethod
    def validate_priority(cls, v: Optional[str]) -> Optional[str]:
        if v is not None and v not in ("urgent", "high", "normal"):
            raise ValueError("Приоритет: urgent, high или normal")
        return v

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            valid = ["new", "in_progress", "waiting", "on_review",
                     "completed", "cancelled", "frozen"]
            if v not in valid:
                raise ValueError(f"Статус: {', '.join(valid)}")
        return v


class TaskHistoryResponse(BaseModel):
    """Ответ: запись из истории задачи"""
    id: int
    field: str
    old_value: Optional[str] = None
    new_value: str
    user_id: int
    user_name: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class TaskAttachmentResponse(BaseModel):
    """Ответ: прикреплённый объект к задаче"""
    id: int
    document_id: Optional[int] = None
    folder_id: Optional[int] = None
    declaration_id: Optional[int] = None
    certificate_id: Optional[int] = None
    # Названия для отображения
    document_name: Optional[str] = None
    folder_name: Optional[str] = None
    declaration_number: Optional[str] = None
    certificate_type: Optional[str] = None

    class Config:
        from_attributes = True


class TaskResponse(BaseModel):
    """Полные данные задачи"""
    id: int
    target_company_id: int
    target_company_name: Optional[str] = None
    target_user_id: int
    target_user_name: Optional[str] = None
    title: str
    note: Optional[str] = None
    priority: str
    status: str
    deadline: date
    is_overdue: bool = False

    # Создатель
    creator_company_id: int
    creator_company_name: Optional[str] = None
    creator_user_id: int
    creator_user_name: Optional[str] = None

    # Вложения и история
    attachments: List[TaskAttachmentResponse] = []
    history: List[TaskHistoryResponse] = []

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class TaskShort(BaseModel):
    """Краткие данные задачи"""
    id: int
    title: str
    priority: str
    status: str
    deadline: date
    is_overdue: bool = False
    target_user_name: Optional[str] = None
    creator_user_name: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class TaskSearch(BaseModel):
    """Фильтры поиска задач"""
    user_id: Optional[int] = None
    priority: Optional[str] = None
    status: Optional[str] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    target_company_id: Optional[int] = None