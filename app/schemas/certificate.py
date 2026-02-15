"""
Схемы сертификатов.

CertificateCreate — создание сертификата (заявка от декларанта).
CertificateUpdate — обновление данных сертификата.
CertificateResponse — ответ с данными сертификата.
CertificateStatusUpdate — обновление статуса сертификатчиком.
CertificateSearch — фильтры поиска.
"""

from pydantic import BaseModel, field_validator
from typing import Optional, List
from datetime import date, datetime


class CertificateCreate(BaseModel):
    """Создание заявки на сертификат (декларант)"""
    certifier_company_id: Optional[int] = None
    is_self: bool = False
    certificate_type: str
    deadline: date
    certificate_number: Optional[str] = None
    is_number_by_certifier: bool = False
    client_id: int
    declaration_ids: Optional[List[int]] = []
    note: Optional[str] = None
    attachment_document_ids: Optional[List[int]] = []
    attachment_folder_ids: Optional[List[int]] = []

    @field_validator("certificate_type")
    @classmethod
    def validate_certificate_type(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 1:
            raise ValueError("Тип сертификата не может быть пустым")
        return v


class CertificateUpdate(BaseModel):
    """Обновление сертификата (декларант)"""
    certifier_company_id: Optional[int] = None
    is_self: Optional[bool] = None
    certificate_type: Optional[str] = None
    deadline: Optional[date] = None
    certificate_number: Optional[str] = None
    is_number_by_certifier: Optional[bool] = None
    client_id: Optional[int] = None
    declaration_ids: Optional[List[int]] = None
    note: Optional[str] = None
    attachment_document_ids: Optional[List[int]] = None
    attachment_folder_ids: Optional[List[int]] = None


class CertificateNumberFill(BaseModel):
    """Заполнение номера сертификата (сертификатчик)"""
    certificate_number: str

    @field_validator("certificate_number")
    @classmethod
    def validate_number(cls, v: str) -> str:
        v = v.strip()
        if len(v) < 1:
            raise ValueError("Номер сертификата не может быть пустым")
        return v


class CertificateStatusUpdate(BaseModel):
    """Обновление статуса сертификата (сертификатчик)"""
    status: str
    rejection_note: Optional[str] = None

    @field_validator("status")
    @classmethod
    def validate_status(cls, v: str) -> str:
        valid = [
            "in_progress", "waiting_payment", "on_review",
            "review_confirmed", "payment_confirmed", "completed", "rejected"
        ]
        if v not in valid:
            raise ValueError(f"Неверный статус. Допустимые: {', '.join(valid)}")
        return v


class CertificateConfirmReview(BaseModel):
    """Подтверждение проверки декларантом"""
    pass


class CertificateConfirmPayment(BaseModel):
    """Подтверждение оплаты сертификатчиком"""
    pass


class CertificateActionResponse(BaseModel):
    """Ответ: действие по сертификату"""
    id: int
    action: str
    description: Optional[str] = None
    old_value: Optional[str] = None
    new_value: Optional[str] = None
    user_id: int
    user_name: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class CertificateFileResponse(BaseModel):
    """Ответ: файл сертификата"""
    id: int
    file_path: str
    original_filename: str
    file_type: str
    uploaded_by: int
    uploader_name: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class CertificateDeclarationResponse(BaseModel):
    """Ответ: привязанная декларация"""
    id: int
    declaration_id: int
    display_number: Optional[str] = None

    class Config:
        from_attributes = True


class CertificateAttachmentResponse(BaseModel):
    """Ответ: прикреплённый документ/папка"""
    id: int
    document_id: Optional[int] = None
    folder_id: Optional[int] = None
    document_name: Optional[str] = None
    folder_name: Optional[str] = None

    class Config:
        from_attributes = True


class CertificateResponse(BaseModel):
    """Полные данные сертификата"""
    id: int
    certifier_company_id: Optional[int] = None
    certifier_company_name: Optional[str] = None
    is_self: bool
    certificate_type: str
    deadline: date
    certificate_number: Optional[str] = None
    is_number_by_certifier: bool
    client_id: int
    client_name: Optional[str] = None
    note: Optional[str] = None
    status: str
    rejection_note: Optional[str] = None
    send_date: datetime

    # Декларант
    declarant_company_id: int
    declarant_company_name: Optional[str] = None
    declarant_user_id: int
    declarant_user_name: Optional[str] = None

    # Сертификатчик
    assigned_user_id: Optional[int] = None
    assigned_user_name: Optional[str] = None

    # Вложения
    files: List[CertificateFileResponse] = []
    attachments: List[CertificateAttachmentResponse] = []
    declarations: List[CertificateDeclarationResponse] = []
    actions: List[CertificateActionResponse] = []

    created_at: datetime
    updated_at: datetime

    class Config:
        from_attributes = True


class CertificateShort(BaseModel):
    """Краткие данные для списков"""
    id: int
    certificate_type: str
    certificate_number: Optional[str] = None
    status: str
    deadline: date
    client_name: Optional[str] = None
    certifier_company_name: Optional[str] = None
    declarant_company_name: Optional[str] = None
    declarant_user_name: Optional[str] = None
    assigned_user_name: Optional[str] = None
    send_date: datetime

    class Config:
        from_attributes = True


class CertificateSearch(BaseModel):
    """Фильтры поиска сертификатов"""
    # Для декларантов
    certifier_company_id: Optional[int] = None
    # Для сертификатчиков
    declarant_company_id: Optional[int] = None
    certificate_number: Optional[str] = None
    client_id: Optional[int] = None
    status: Optional[str] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    user_id: Optional[int] = None


class CertificateRedirect(BaseModel):
    """Перенаправление сертификата другому сотруднику"""
    target_user_id: int


class CertificateAssign(BaseModel):
    """Назначение сертификата сотруднику (директор сертификатчиков)"""
    assigned_user_id: int