"""
Скрипт создания администратора.

Запуск: python -m scripts.create_admin

Создаёт пользователя-администратора с указанными данными.
Telegram Chat ID используется для получения кодов входа.
"""

import sys
import os

# Добавляем корень проекта в путь
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.database import SessionLocal, engine, Base
from app.models.user import User
from app.utils.security import hash_password


def create_admin():
    """Интерактивное создание администратора"""
    print("=" * 50)
    print("  Создание администратора CRM")
    print("=" * 50)
    print()

    # Создаём таблицы если не существуют
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()

    # Проверяем есть ли уже админ
    existing_admin = db.query(User).filter(User.is_admin == True).first()
    if existing_admin:
        print(f"⚠️  Администратор уже существует:")
        print(f"   Имя: {existing_admin.full_name}")
        print(f"   Email: {existing_admin.email}")
        print()
        answer = input("Создать нового? (да/нет): ").strip().lower()
        if answer not in ("да", "yes", "y", "д"):
            print("Отменено.")
            db.close()
            return

    print()
    full_name = input("Полное имя: ").strip()
    email = input("Email (логин для входа): ").strip()
    phone = input("Номер телефона: ").strip()
    password = input("Пароль: ").strip()
    telegram_chat_id = input("Telegram Chat ID: ").strip()

    if not all([full_name, email, phone, password, telegram_chat_id]):
        print("❌ Все поля обязательны!")
        db.close()
        return

    # Проверка уникальности email
    existing_email = db.query(User).filter(User.email == email).first()
    if existing_email:
        print(f"❌ Пользователь с email {email} уже существует!")
        db.close()
        return

    # Создание
    admin = User(
        full_name=full_name,
        email=email,
        phone=phone,
        activity_type="declarant",
        password_hash=hash_password(password),
        telegram_chat_id=telegram_chat_id,
        is_active=True,
        is_admin=True,
        sound_enabled=True
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)

    print()
    print("=" * 50)
    print("  ✅ Администратор создан!")
    print("=" * 50)
    print(f"  ID: {admin.id}")
    print(f"  Имя: {admin.full_name}")
    print(f"  Email: {admin.email}")
    print(f"  Telegram: {admin.telegram_chat_id}")
    print()
    print("  Для получения кода входа:")
    print("  Отправьте /admin_code в Telegram-бот")
    print("=" * 50)

    db.close()


if __name__ == "__main__":
    create_admin()