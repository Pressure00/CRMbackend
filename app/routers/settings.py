"""
Роутер настроек пользователя.

Изменение имени, телефона, email, пароля, фото профиля.
Для изменения email и пароля требуется подтверждение через Telegram.
"""

from fastapi import (
    APIRouter, Depends, HTTPException, status,
    UploadFile, File
)
from sqlalchemy.orm import Session
from typing import Optional
import secrets

from app.database import get_db
from app.dependencies.auth import get_current_user
from app.models.user import User
from app.utils.security import hash_password, verify_password
from app.schemas.user import UserUpdate, PasswordChange, EmailChange, UserResponse
from app.services.file_service import file_service
from app.services.telegram_service import telegram_service

router = APIRouter()

# Временное хранилище кодов подтверждения (в проде использовать Redis)
_confirmation_codes = {}


@router.get("/profile", response_model=UserResponse)
def get_profile(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Получить данные профиля"""
    from app.models.company import CompanyMember, Company

    response = UserResponse(
        id=current_user.id,
        full_name=current_user.full_name,
        email=current_user.email,
        phone=current_user.phone,
        activity_type=current_user.activity_type,
        avatar_url=current_user.avatar_url,
        sound_enabled=current_user.sound_enabled,
        is_active=current_user.is_active,
        created_at=current_user.created_at
    )

    membership = db.query(CompanyMember).filter(
        CompanyMember.user_id == current_user.id,
        CompanyMember.is_active == True
    ).first()
    if membership:
        company = db.query(Company).filter(
            Company.id == membership.company_id
        ).first()
        if company:
            response.company_id = company.id
            response.company_name = company.name
            response.company_inn = company.inn
            response.role = membership.role

    return response


@router.put("/profile")
def update_profile(
    body: UserUpdate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Изменить имя и/или телефон"""
    if body.full_name is not None:
        current_user.full_name = body.full_name
    if body.phone is not None:
        current_user.phone = body.phone

    db.commit()
    return {"message": "Профиль обновлён"}


@router.post("/avatar")
async def upload_avatar(
    file: UploadFile = File(...),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Загрузить фото профиля"""
    # Удалить старый аватар
    if current_user.avatar_url:
        file_service.delete_file(current_user.avatar_url)

    avatar_path = await file_service.save_avatar(file)
    current_user.avatar_url = avatar_path
    db.commit()

    return {
        "message": "Фото профиля обновлено",
        "avatar_url": avatar_path
    }


@router.delete("/avatar")
def delete_avatar(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Удалить фото профиля"""
    if current_user.avatar_url:
        file_service.delete_file(current_user.avatar_url)
        current_user.avatar_url = None
        db.commit()

    return {"message": "Фото профиля удалено"}


@router.post("/change-password/request")
async def request_password_change(
    body: PasswordChange,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Запрос на изменение пароля.

    Шаг 1: Проверить старый пароль
    Шаг 2: Отправить код подтверждения в Telegram
    """
    # Проверка старого пароля
    if not verify_password(body.old_password, current_user.password_hash):
        raise HTTPException(
            status_code=400,
            detail="Неверный текущий пароль"
        )

    # Проверка Telegram
    if not current_user.telegram_chat_id:
        raise HTTPException(
            status_code=400,
            detail=(
                "Telegram-бот не подключён к вашему аккаунту. "
                "Для изменения пароля необходимо запустить Telegram-бот."
            )
        )

    # Генерация и отправка кода
    code = secrets.token_hex(3).upper()  # 6 символов
    _confirmation_codes[f"password_{current_user.id}"] = {
        "code": code,
        "new_password": body.new_password
    }

    await telegram_service.send_confirmation_code(
        current_user.telegram_chat_id,
        action="Изменение пароля",
        code=code
    )

    return {"message": "Код подтверждения отправлен в Telegram"}


@router.post("/change-password/confirm")
def confirm_password_change(
    code: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Подтверждение изменения пароля с кодом из Telegram.
    """
    key = f"password_{current_user.id}"
    stored = _confirmation_codes.get(key)

    if not stored:
        raise HTTPException(
            status_code=400,
            detail="Код подтверждения не найден. Сначала запросите изменение."
        )

    if stored["code"] != code.upper():
        raise HTTPException(
            status_code=400,
            detail="Неверный код подтверждения"
        )

    # Изменяем пароль
    current_user.password_hash = hash_password(stored["new_password"])
    db.commit()

    # Очищаем код
    del _confirmation_codes[key]

    return {"message": "Пароль успешно изменён"}


@router.post("/change-email/request")
async def request_email_change(
    body: EmailChange,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Запрос на изменение электронной почты.
    Отправляет код подтверждения в Telegram.
    """
    # Проверка уникальности нового email
    existing = db.query(User).filter(
        User.email == body.new_email,
        User.id != current_user.id
    ).first()
    if existing:
        raise HTTPException(
            status_code=400,
            detail="Этот email уже используется"
        )

    if not current_user.telegram_chat_id:
        raise HTTPException(
            status_code=400,
            detail=(
                "Telegram-бот не подключён к вашему аккаунту. "
                "Для изменения email необходимо запустить Telegram-бот."
            )
        )

    code = secrets.token_hex(3).upper()
    _confirmation_codes[f"email_{current_user.id}"] = {
        "code": code,
        "new_email": body.new_email
    }

    await telegram_service.send_confirmation_code(
        current_user.telegram_chat_id,
        action=f"Изменение email на {body.new_email}",
        code=code
    )

    return {"message": "Код подтверждения отправлен в Telegram"}


@router.post("/change-email/confirm")
def confirm_email_change(
    code: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Подтверждение изменения email с кодом из Telegram"""
    key = f"email_{current_user.id}"
    stored = _confirmation_codes.get(key)

    if not stored:
        raise HTTPException(
            status_code=400,
            detail="Код подтверждения не найден"
        )

    if stored["code"] != code.upper():
        raise HTTPException(
            status_code=400,
            detail="Неверный код подтверждения"
        )

    current_user.email = stored["new_email"]
    db.commit()

    del _confirmation_codes[key]
    return {"message": "Электронная почта успешно изменена"}


@router.post("/link-telegram")
def link_telegram(
    telegram_chat_id: str,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Привязать Telegram Chat ID к аккаунту"""
    # Проверка уникальности
    existing = db.query(User).filter(
        User.telegram_chat_id == telegram_chat_id,
        User.id != current_user.id
    ).first()
    if existing:
        raise HTTPException(
            status_code=400,
            detail="Этот Telegram аккаунт уже привязан к другому пользователю"
        )

    current_user.telegram_chat_id = telegram_chat_id
    db.commit()
    return {"message": "Telegram привязан к аккаунту"}