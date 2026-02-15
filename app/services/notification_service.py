"""
Сервис уведомлений.

Централизованная отправка уведомлений:
- Сохранение в БД (таблица notifications)
- Отправка в Telegram-бот (если подключён)

Все уведомления создаются через этот сервис.
"""

from typing import Optional, Dict, Any, List
from sqlalchemy.orm import Session
from datetime import datetime
import json

from app.models.request import Notification
from app.models.user import User
from app.config import settings


class NotificationService:
    """Сервис для создания и отправки уведомлений"""

    def __init__(self, db: Session):
        self.db = db

    def create(
        self,
        user_id: int,
        type: str,
        title: str,
        message: Optional[str] = None,
        data: Optional[Dict[str, Any]] = None
    ) -> Notification:
        """
        Создать уведомление для пользователя.

        Args:
            user_id: ID получателя
            type: Тип уведомления (см. NotificationType)
            title: Заголовок
            message: Текст уведомления
            data: Дополнительные данные (JSON)

        Returns:
            Созданное уведомление
        """
        notification = Notification(
            user_id=user_id,
            type=type,
            title=title,
            message=message,
            data=data,
            is_read=False,
            created_at=datetime.utcnow()
        )
        self.db.add(notification)
        self.db.flush()  # Чтобы получить ID без коммита

        # Отправка в Telegram (асинхронно)
        self._send_telegram(user_id, title, message)

        return notification

    def create_bulk(
        self,
        user_ids: List[int],
        type: str,
        title: str,
        message: Optional[str] = None,
        data: Optional[Dict[str, Any]] = None
    ) -> List[Notification]:
        """
        Создать одинаковое уведомление для нескольких пользователей.

        Args:
            user_ids: Список ID получателей
            type: Тип уведомления
            title: Заголовок
            message: Текст
            data: Дополнительные данные

        Returns:
            Список созданных уведомлений
        """
        notifications = []
        for user_id in user_ids:
            notif = Notification(
                user_id=user_id,
                type=type,
                title=title,
                message=message,
                data=data,
                is_read=False,
                created_at=datetime.utcnow()
            )
            self.db.add(notif)
            notifications.append(notif)
            self._send_telegram(user_id, title, message)

        self.db.flush()
        return notifications

    def mark_read(self, notification_id: int, user_id: int) -> bool:
        """
        Отметить уведомление как прочитанное.

        Returns:
            True если успешно, False если не найдено
        """
        notif = self.db.query(Notification).filter(
            Notification.id == notification_id,
            Notification.user_id == user_id
        ).first()

        if notif:
            notif.is_read = True
            return True
        return False

    def mark_all_read(self, user_id: int) -> int:
        """
        Отметить все уведомления пользователя как прочитанные.

        Returns:
            Количество отмеченных
        """
        count = self.db.query(Notification).filter(
            Notification.user_id == user_id,
            Notification.is_read == False
        ).update({"is_read": True})
        return count

    def get_unread_count(self, user_id: int) -> int:
        """Получить количество непрочитанных уведомлений"""
        return self.db.query(Notification).filter(
            Notification.user_id == user_id,
            Notification.is_read == False
        ).count()

    def get_notifications(
        self,
        user_id: int,
        limit: int = 50,
        offset: int = 0,
        unread_only: bool = False
    ) -> List[Notification]:
        """
        Получить уведомления пользователя.

        Args:
            user_id: ID пользователя
            limit: Максимум записей
            offset: Смещение
            unread_only: Только непрочитанные

        Returns:
            Список уведомлений
        """
        query = self.db.query(Notification).filter(
            Notification.user_id == user_id
        )

        if unread_only:
            query = query.filter(Notification.is_read == False)

        return query.order_by(
            Notification.created_at.desc()
        ).offset(offset).limit(limit).all()

    def _send_telegram(
        self,
        user_id: int,
        title: str,
        message: Optional[str] = None
    ):
        """
        Отправить уведомление в Telegram.
        Вызывается внутренне при создании уведомления.
        Фактическая отправка происходит асинхронно через бот.
        """
        try:
            user = self.db.query(User).filter(User.id == user_id).first()
            if user and user.telegram_chat_id and settings.TELEGRAM_BOT_TOKEN:
                # Сохраняем в очередь для отправки ботом
                # Реальная отправка будет в telegram_queue
                pass  # Будет реализовано в bot/handlers.py
        except Exception:
            pass  # Не прерываем основной процесс при ошибке Telegram


def notify_admin(
    db: Session,
    title: str,
    message: Optional[str] = None,
    data: Optional[Dict[str, Any]] = None
) -> Optional[Notification]:
    """
    Отправить уведомление администратору.

    Args:
        db: Сессия базы данных
        title: Заголовок
        message: Текст
        data: Дополнительные данные

    Returns:
        Уведомление или None если админ не найден
    """
    admin = db.query(User).filter(User.is_admin == True).first()
    if admin:
        service = NotificationService(db)
        return service.create(
            user_id=admin.id,
            type="request",
            title=title,
            message=message,
            data=data
        )
    return None


def notify_company_director(
    db: Session,
    company_id: int,
    title: str,
    message: Optional[str] = None,
    data: Optional[Dict[str, Any]] = None
) -> Optional[Notification]:
    """
    Отправить уведомление директору фирмы.
    Если директор не назначен — отправить админу.

    Args:
        db: Сессия базы данных
        company_id: ID фирмы
        title: Заголовок
        message: Текст
        data: Дополнительные данные

    Returns:
        Уведомление или None
    """
    from app.models.company import CompanyMember

    director_member = db.query(CompanyMember).filter(
        CompanyMember.company_id == company_id,
        CompanyMember.role == "director",
        CompanyMember.is_active == True
    ).first()

    if director_member:
        service = NotificationService(db)
        return service.create(
            user_id=director_member.user_id,
            type="request",
            title=title,
            message=message,
            data=data
        )
    else:
        # Директор не назначен — уведомить админа
        return notify_admin(db, title, message, data)