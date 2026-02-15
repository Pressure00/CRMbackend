"""
Схемы деклараций.

DeclarationCreate — создание новой декларации.
DeclarationUpdate — обновление декларации.
DeclarationResponse — ответ с данными декларации.
DeclarationVehicle — транспорт для декларации.
DeclarationGroupCreate — создание группы деклараций.
DeclarationSearch — фильтры поиска деклараций.
"""

from pydantic import BaseModel, field_validator
from typing import Optional, List
from datetime import date, datetime


class DeclarationVehicleSchema(BaseModel):
    """Транспортное средство"""
    vehicle_type: str
    vehicle_number: str

    @field_validator("vehicle_type")
    @classmethod
    def validate_vehicle_type(cls, v: str) -> str:
        valid_types = [
            "10/МОРСКОЙ", "20/ЖД", "30/АВТО", "40/АВИА",
            "71/ТРУБОПРОВОД", "72/ЛЭП", "80/РЕЧНОЙ", "90/САМОХОД"
        ]
        if v not in valid_types:
            raise ValueError(f"Неверный тип транспорта. Допустимые: {', '.join(valid_types)}")
        return v


class DeclarationCreate(BaseModel):
    """Создание декларации"""
    post_number: str
    send_date: date
    declaration_number: str
    client_id: int
    regime: str
    vehicles: List[DeclarationVehicleSchema]
    note: Optional[str] = None
    attachment_document_ids: Optional[List[int]] = []
    attachment_folder_ids: Optional[List[int]] = []

    @field_validator("post_number")
    @classmethod
    def validate_post_number(cls, v: str) -> str:
        v = v.strip()
        if len(v) != 5:
            raise ValueError("Номер поста должен состоять из 5 цифр")
        if not v.isdigit():
            raise ValueError("Номер поста должен содержать только цифры")
        return v

    @field_validator("declaration_number")
    @classmethod
    def validate_declaration_number(cls, v: str) -> str:
        v = v.strip()
        if len(v) != 7:
            raise ValueError("Номер декларации должен состоять из 7 цифр")
        if not v.isdigit():
            raise ValueError("Номер декларации должен содержать только цифры")
        return v

    @field_validator("regime")
    @classmethod
    def validate_regime(cls, v: str) -> str:
        valid_regimes = [
            "ЭК/10", "ЭК/11", "ЭК/12", "ИМ/40", "ИМ/41", "ИМ/42",
            "ИМ/51", "ЭК/51", "ЭК/61", "ИМ/61", "ИМ/70", "ИМ/71",
            "ЭК/71", "ИМ/72", "ЭК/72", "ИМ/73", "ЭК/73", "ИМ/74",
            "ЭК/74", "ИМ/75", "ЭК/75", "ИМ/76", "ТР/80", "НД/40",
            "ПР/40", "ПЕ/40", "ВД/40", "ВД/10", "ВД/74"
        ]
        if v not in valid_regimes:
            raise ValueError(f"Неверный режим декларации")
        return v

    @field_validator("vehicles")
    @classmethod
    def validate_vehicles(cls, v: List) -> List:
        if not v or len(v) == 0:
            raise ValueError("Необходимо добавить хотя бы одно транспортное средство")
        return v


class DeclarationUpdate(BaseModel):
    """Обновление декларации"""
    post_number: Optional[str] = None
    send_date: Optional[date] = None
    declaration_number: Optional[str] = None
    client_id: Optional[int] = None
    regime: Optional[str] = None
    vehicles: Optional[List[DeclarationVehicleSchema]] = None
    note: Optional[str] = None
    attachment_document_ids: Optional[List[int]] = None
    attachment_folder_ids: Optional[List[int]] = None

    @field_validator("post_number")
    @classmethod
    def validate_post_number(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = v.strip()
            if len(v) != 5 or not v.isdigit():
                raise ValueError("Номер поста: 5 цифр")
        return v

    @field_validator("declaration_number")
    @classmethod
    def validate_declaration_number(cls, v: Optional[str]) -> Optional[str]:
        if v is not None:
            v = v.strip()
            if len(v) != 7 or not v.isdigit():
                raise ValueError("Номер декларации: 7 цифр")
        return v


class DeclarationVehicleResponse(BaseModel):
    """Ответ: транспорт декларации"""
    id: int
    vehicle_type: str
    vehicle_number: str

    class Config:
        from_attributes = True


class DeclarationAttachmentResponse(BaseModel):
    """Ответ: прикреплённый документ/папка"""
    id: int
    document_id: Optional[int] = None
    folder_id: Optional[int] = None
    document_name: Optional[str] = None
    folder_name: Optional[str] = None

    class Config:
        from_attributes = True


class DeclarationResponse(BaseModel):
    """Полные данные декларации"""
    id: int
    post_number: str
    send_date: date
    declaration_number: str
    display_number: str
    client_id: int
    client_name: Optional[str] = None
    regime: str
    note: Optional[str] = None
    company_id: int
    user_id: int
    user_name: Optional[str] = None
    group_id: Optional[int] = None
    group_name: Optional[str] = None
    vehicles: List[DeclarationVehicleResponse] = []
    attachments: List[DeclarationAttachmentResponse] = []
    created_at: datetime
    updated_at: datetime
    # Связанные сертификаты и задачи (количество)
    certificates_count: Optional[int] = 0
    tasks_count: Optional[int] = 0

    class Config:
        from_attributes = True


class DeclarationShort(BaseModel):
    """Краткие данные декларации для списков"""
    id: int
    display_number: str
    client_name: Optional[str] = None
    regime: str
    user_name: Optional[str] = None
    group_id: Optional[int] = None
    group_name: Optional[str] = None
    created_at: datetime

    class Config:
        from_attributes = True


class DeclarationGroupCreate(BaseModel):
    """Создание группы деклараций"""
    name: str
    declaration_ids: List[int]


class DeclarationGroupResponse(BaseModel):
    """Ответ: группа деклараций"""
    id: int
    name: str
    declarations: List[DeclarationShort] = []
    created_at: datetime

    class Config:
        from_attributes = True


class DeclarationSearch(BaseModel):
    """Фильтры поиска деклараций"""
    post_number: Optional[str] = None
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    declaration_number: Optional[str] = None
    client_id: Optional[int] = None
    regime: Optional[str] = None
    vehicle_number: Optional[str] = None
    vehicle_type: Optional[str] = None
    user_id: Optional[int] = None  # Фильтр по сотруднику
    group_id: Optional[int] = None


class DeclarationRedirect(BaseModel):
    """Перенаправление декларации другому сотруднику"""
    target_user_id: int


class DeclarationGroupAdd(BaseModel):
    """Добавление декларации в группу"""
    group_id: int


class DeclarationGroupRemove(BaseModel):
    """Удаление декларации из группы"""
    pass  # Просто убираем group_id