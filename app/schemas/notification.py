"""
Схемы уведомлений.

NotificationResponse — данные уведомления.
SoundToggle — включение/отключение звука.
"""

from pydantic import BaseModel
from typing import Optional, Dict, Any, List
from datetime import datetime


class NotificationResponse(BaseModel):
    """Полные данные уведомления"""
    id: int
    user_id: int
    type: str
    title: str
    message: Optional[str] = None
    is_read: bool = False
    data: Optional[Dict[str, Any]] = None
    created_at: datetime

    class Config:
        from_attributes = True


class NotificationShort(BaseModel):
    """Краткие данные для списка"""
    id: int
    type: str
    title: str
    is_read: bool = False
    created_at: datetime

    class Config:
        from_attributes = True


class NotificationList(BaseModel):
    """Список уведомлений с количеством непрочитанных"""
    notifications: List[NotificationResponse] = []
    unread_count: int = 0
    total: int = 0


class MarkReadRequest(BaseModel):
    """Отметить уведомления как прочитанные"""
    notification_ids: Optional[List[int]] = None  # None = отметить все


class SoundToggle(BaseModel):
    """Включение/отключение звука уведомлений"""
    enabled: bool