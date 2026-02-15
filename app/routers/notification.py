"""
Роутер уведомлений.

Получение, прочтение, управление звуком.
"""

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session
from typing import List, Optional

from app.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.models.request import Notification
from app.schemas.notification import (
    NotificationResponse, NotificationList,
    MarkReadRequest, SoundToggle
)
from app.services.notification_service import NotificationService

router = APIRouter()


@router.get("/", response_model=NotificationList)
def get_notifications(
    unread_only: bool = False,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Получить уведомления текущего пользователя"""
    service = NotificationService(db)

    notifications = service.get_notifications(
        user_id=current_user.id,
        limit=limit,
        offset=skip,
        unread_only=unread_only
    )

    unread_count = service.get_unread_count(current_user.id)

    total = db.query(Notification).filter(
        Notification.user_id == current_user.id
    ).count()

    notif_list = [
        NotificationResponse(
            id=n.id,
            user_id=n.user_id,
            type=n.type,
            title=n.title,
            message=n.message,
            is_read=n.is_read,
            data=n.data,
            created_at=n.created_at
        )
        for n in notifications
    ]

    return NotificationList(
        notifications=notif_list,
        unread_count=unread_count,
        total=total
    )


@router.get("/unread-count")
def get_unread_count(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Получить количество непрочитанных уведомлений"""
    service = NotificationService(db)
    count = service.get_unread_count(current_user.id)
    return {"unread_count": count}


@router.post("/mark-read")
def mark_notifications_read(
    body: MarkReadRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Отметить уведомления как прочитанные.
    Если notification_ids = None — отметить все.
    """
    service = NotificationService(db)

    if body.notification_ids is None:
        count = service.mark_all_read(current_user.id)
        db.commit()
        return {"message": f"Все уведомления прочитаны ({count})"}
    else:
        marked = 0
        for nid in body.notification_ids:
            if service.mark_read(nid, current_user.id):
                marked += 1
        db.commit()
        return {"message": f"Прочитано {marked} уведомлений"}


@router.post("/{notification_id}/read")
def mark_single_read(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Отметить одно уведомление как прочитанное"""
    service = NotificationService(db)
    success = service.mark_read(notification_id, current_user.id)
    if not success:
        raise HTTPException(status_code=404, detail="Уведомление не найдено")
    db.commit()
    return {"message": "Уведомление прочитано"}


@router.delete("/{notification_id}")
def delete_notification(
    notification_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Удалить уведомление"""
    notif = db.query(Notification).filter(
        Notification.id == notification_id,
        Notification.user_id == current_user.id
    ).first()
    if not notif:
        raise HTTPException(status_code=404, detail="Уведомление не найдено")

    db.delete(notif)
    db.commit()
    return {"message": "Уведомление удалено"}


@router.delete("/")
def clear_all_notifications(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Удалить все уведомления"""
    count = db.query(Notification).filter(
        Notification.user_id == current_user.id
    ).delete()
    db.commit()
    return {"message": f"Удалено {count} уведомлений"}


@router.post("/sound")
def toggle_sound(
    body: SoundToggle,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Включить/отключить звук уведомлений"""
    current_user.sound_enabled = body.enabled
    db.commit()
    status_text = "включён" if body.enabled else "отключён"
    return {"message": f"Звук {status_text}", "sound_enabled": body.enabled}


@router.get("/sound-status")
def get_sound_status(
    current_user: User = Depends(get_current_user)
):
    """Получить текущий статус звука"""
    return {"sound_enabled": current_user.sound_enabled}