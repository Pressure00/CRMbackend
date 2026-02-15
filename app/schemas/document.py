"""
Схемы документов и папок.

FolderCreate — создание папки.
FolderResponse — ответ с данными папки.
DocumentResponse — ответ с данными документа.
"""

from pydantic import BaseModel, field_validator
from typing import Optional, List
from datetime import datetime


class FolderCreate(BaseModel):
    """Создание папки"""
    name: str
    access_type: str = "public"  # public или private
    parent_folder_id: Optional[int] = None
    client_id: Optional[int] = None
    granted_user_ids: Optional[List[int]] = []

    @field_validator("name")
    @classmethod
    def validate_name(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 1:
            raise ValueError("Название папки не может быть пустым")
        if len(v) > 255:
            raise ValueError("Название папки: максимум 255 символов")
        return v

    @field_validator("access_type")
    @classmethod
    def validate_access_type(cls, v: str) -> str:
        if v not in ("public", "private"):
            raise ValueError("Тип доступа: public или private")
        return v


class FolderUpdate(BaseModel):
    """Обновление папки"""
    name: Optional[str] = None
    access_type: Optional[str] = None
    client_id: Optional[int] = None
    granted_user_ids: Optional[List[int]] = None


class FolderAccessResponse(BaseModel):
    """Ответ: доступ к папке"""
    id: int
    user_id: int
    user_name: Optional[str] = None

    class Config:
        from_attributes = True


class FolderResponse(BaseModel):
    """Полные данные папки"""
    id: int
    name: str
    access_type: str
    parent_folder_id: Optional[int] = None
    company_id: int
    user_id: int
    user_name: Optional[str] = None
    client_id: Optional[int] = None
    client_name: Optional[str] = None
    created_at: datetime
    documents_count: int = 0
    subfolders_count: int = 0
    access_list: List[FolderAccessResponse] = []

    class Config:
        from_attributes = True


class FolderShort(BaseModel):
    """Краткие данные папки"""
    id: int
    name: str
    access_type: str
    documents_count: int = 0
    subfolders_count: int = 0
    client_name: Optional[str] = None

    class Config:
        from_attributes = True


class DocumentResponse(BaseModel):
    """Полные данные документа"""
    id: int
    filename: str
    original_filename: str
    file_path: str
    file_size: Optional[int] = None
    mime_type: Optional[str] = None
    folder_id: Optional[int] = None
    folder_name: Optional[str] = None
    company_id: int
    user_id: int
    user_name: Optional[str] = None
    client_id: Optional[int] = None
    client_name: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class DocumentShort(BaseModel):
    """Краткие данные документа"""
    id: int
    original_filename: str
    file_size: Optional[int] = None
    mime_type: Optional[str] = None
    user_name: Optional[str] = None
    client_name: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class DocumentMoveRequest(BaseModel):
    """Перемещение документа в папку"""
    folder_id: Optional[int] = None


class DocumentClientAttach(BaseModel):
    """Привязка документа к клиенту"""
    client_id: int


class FolderClientAttach(BaseModel):
    """Привязка папки к клиенту"""
    client_id: int


class DocumentSearch(BaseModel):
    """Фильтры поиска документов"""
    user_id: Optional[int] = None
    client_id: Optional[int] = None
    folder_id: Optional[int] = None
    filename: Optional[str] = None