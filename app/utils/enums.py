"""
Все перечисления (enums) приложения.
Централизованное хранение констант для единообразия.
"""

import enum


class ActivityType(str, enum.Enum):
    """Тип деятельности фирмы/пользователя"""
    DECLARANT = "declarant"          # Декларант
    CERTIFICATION = "certification"  # Сертификация


class UserRole(str, enum.Enum):
    """Роли пользователей"""
    ADMIN = "admin"         # Администратор системы
    DIRECTOR = "director"   # Директор фирмы
    SENIOR = "senior"       # Старший сотрудник
    EMPLOYEE = "employee"   # Обычный сотрудник


class DeclarationRegime(str, enum.Enum):
    """Режимы декларации"""
    EK_10 = "ЭК/10"
    EK_11 = "ЭК/11"
    EK_12 = "ЭК/12"
    IM_40 = "ИМ/40"
    IM_41 = "ИМ/41"
    IM_42 = "ИМ/42"
    IM_51 = "ИМ/51"
    EK_51 = "ЭК/51"
    EK_61 = "ЭК/61"
    IM_61 = "ИМ/61"
    IM_70 = "ИМ/70"
    IM_71 = "ИМ/71"
    EK_71 = "ЭК/71"
    IM_72 = "ИМ/72"
    EK_72 = "ЭК/72"
    IM_73 = "ИМ/73"
    EK_73 = "ЭК/73"
    IM_74 = "ИМ/74"
    EK_74 = "ЭК/74"
    IM_75 = "ИМ/75"
    EK_75 = "ЭК/75"
    IM_76 = "ИМ/76"
    TR_80 = "ТР/80"
    ND_40 = "НД/40"
    PR_40 = "ПР/40"
    PE_40 = "ПЕ/40"
    VD_40 = "ВД/40"
    VD_10 = "ВД/10"
    VD_74 = "ВД/74"


class VehicleType(str, enum.Enum):
    """Типы транспорта"""
    SEA = "10/МОРСКОЙ"
    RAIL = "20/ЖД"
    AUTO = "30/АВТО"
    AIR = "40/АВИА"
    PIPELINE = "71/ТРУБОПРОВОД"
    POWERLINE = "72/ЛЭП"
    RIVER = "80/РЕЧНОЙ"
    SELF_PROPELLED = "90/САМОХОД"


class CertificateStatus(str, enum.Enum):
    """Статусы сертификата"""
    IN_PROGRESS = "in_progress"          # В процессе
    WAITING_PAYMENT = "waiting_payment"  # Ждём оплату
    ON_REVIEW = "on_review"              # Отправлен на проверку
    REVIEW_CONFIRMED = "review_confirmed"  # Проверка подтверждена
    PAYMENT_CONFIRMED = "payment_confirmed"  # Оплата подтверждена
    COMPLETED = "completed"              # Завершён
    REJECTED = "rejected"                # Отклонён


class TaskPriority(str, enum.Enum):
    """Приоритет задачи"""
    URGENT = "urgent"   # Срочный
    HIGH = "high"       # Высокий приоритет
    NORMAL = "normal"   # Обычный


class TaskStatus(str, enum.Enum):
    """Статус задачи"""
    NEW = "new"               # Новая
    IN_PROGRESS = "in_progress"  # В работе
    WAITING = "waiting"       # Ожидание
    ON_REVIEW = "on_review"   # На проверке
    COMPLETED = "completed"   # Завершена
    CANCELLED = "cancelled"   # Отменена
    FROZEN = "frozen"         # Заморожена


class AccessType(str, enum.Enum):
    """Тип доступности"""
    PRIVATE = "private"  # Только для себя
    PUBLIC = "public"    # Общедоступный


class RequestType(str, enum.Enum):
    """Типы запросов"""
    COMPANY_REGISTRATION = "company_registration"  # Регистрация фирмы
    USER_JOIN = "user_join"                        # Вступление в фирму
    PARTNERSHIP = "partnership"                    # Сотрудничество
    MESSAGE = "message"                            # Сообщение


class RequestStatus(str, enum.Enum):
    """Статусы запросов"""
    PENDING = "pending"    # В ожидании
    APPROVED = "approved"  # Одобрен
    REJECTED = "rejected"  # Отклонён


class NotificationType(str, enum.Enum):
    """Типы уведомлений"""
    REQUEST = "request"                  # Новый запрос
    CERTIFICATE_STATUS = "cert_status"   # Смена статуса сертификата
    TASK_STATUS = "task_status"          # Смена статуса задачи
    TASK_ASSIGNED = "task_assigned"      # Задача назначена
    DECLARATION_REDIRECT = "decl_redirect"  # Перенаправление декларации
    PARTNERSHIP_REQUEST = "partnership"   # Запрос на сотрудничество
    ADMIN_MESSAGE = "admin_message"      # Сообщение от админа
    USER_BLOCKED = "user_blocked"        # Пользователь заблокирован
    GENERAL = "general"                  # Общее уведомление


class CertificateFileType(str, enum.Enum):
    """Типы файлов сертификата"""
    GENERAL = "general"      # Обычный файл
    REVIEW = "review"        # Файл для проверки
    PAYMENT = "payment"      # Платёжный документ
    COMPLETED = "completed"  # Завершённый сертификат