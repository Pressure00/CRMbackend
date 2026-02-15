"""
Схемы дашборда.

DashboardDeclarant — дашборд для декларантов.
DashboardCertifier — дашборд для сертификатчиков.
DashboardAdmin — дашборд для администратора.
DashboardFilter — фильтры по периоду и сотруднику.
"""

from pydantic import BaseModel
from typing import Optional, List
from datetime import date, datetime


class DashboardFilter(BaseModel):
    """Фильтры для дашборда"""
    date_from: Optional[date] = None
    date_to: Optional[date] = None
    user_id: Optional[int] = None  # Для директора: выбрать конкретного сотрудника


class DeclarationShortDash(BaseModel):
    """Краткие данные декларации для дашборда"""
    id: int
    display_number: str
    client_name: Optional[str] = None
    regime: str
    created_at: datetime

    class Config:
        from_attributes = True


class CertificateShortDash(BaseModel):
    """Краткие данные сертификата для дашборда"""
    id: int
    certificate_type: str
    certificate_number: Optional[str] = None
    status: str
    deadline: date
    certifier_company_name: Optional[str] = None
    declarant_company_name: Optional[str] = None
    send_date: datetime

    class Config:
        from_attributes = True


class DashboardDeclarant(BaseModel):
    """Дашборд для сотрудников-декларантов"""
    # Задачи
    active_tasks: int = 0
    completed_tasks: int = 0
    overdue_tasks: int = 0

    # Декларации
    sent_declarations: int = 0

    # Сертификаты (отправленные сертификатчикам)
    in_progress_certificates: int = 0
    completed_certificates: int = 0
    overdue_certificates: int = 0

    # Списки последних 10
    recent_declarations: List[DeclarationShortDash] = []
    recent_certificates: List[CertificateShortDash] = []

    # Период
    date_from: Optional[date] = None
    date_to: Optional[date] = None

    # Если директор смотрит конкретного сотрудника
    selected_user_id: Optional[int] = None
    selected_user_name: Optional[str] = None


class DashboardCertifier(BaseModel):
    """Дашборд для сотрудников-сертификатчиков"""
    # Задачи
    active_tasks: int = 0
    completed_tasks: int = 0
    overdue_tasks: int = 0

    # Сертификаты
    in_progress_certificates: int = 0
    completed_certificates: int = 0
    overdue_certificates: int = 0

    # Списки последних 10
    recent_in_progress: List[CertificateShortDash] = []
    recent_overdue: List[CertificateShortDash] = []

    # Период
    date_from: Optional[date] = None
    date_to: Optional[date] = None

    # Если директор смотрит конкретного сотрудника
    selected_user_id: Optional[int] = None
    selected_user_name: Optional[str] = None


class GrowthPoint(BaseModel):
    """Точка на графике роста"""
    date: str
    count: int


class DashboardAdmin(BaseModel):
    """Дашборд для администратора"""
    total_companies: int = 0
    total_users: int = 0
    active_requests: int = 0

    # Линейный график роста
    companies_growth: List[GrowthPoint] = []
    users_growth: List[GrowthPoint] = []

    # Последние активные запросы
    recent_requests: List[dict] = []