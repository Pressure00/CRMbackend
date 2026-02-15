"""
Модель пользователя и код администратора.

User — основная таблица пользователей системы.
AdminCode — таблица одноразовых кодов для входа администратора,
            код обновляется каждые 24 часа через Telegram-бота.
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, Text
)
from sqlalchemy.orm import relationship
from app.database import Base


class User(Base):
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)

    # ─── Основные данные ───
    full_name = Column(String(255), nullable=False, comment="Полное имя и фамилия")
    email = Column(String(255), unique=True, nullable=False, index=True, comment="Электронная почта")
    phone = Column(String(50), nullable=False, comment="Номер телефона")
    activity_type = Column(String(50), nullable=False, comment="declarant или certification")
    password_hash = Column(String(255), nullable=False, comment="Хеш пароля")

    # ─── Профиль ───
    avatar_url = Column(String(500), nullable=True, comment="URL фото профиля")
    telegram_chat_id = Column(String(50), nullable=True, unique=True, comment="Telegram Chat ID")

    # ─── Настройки ───
    sound_enabled = Column(Boolean, default=True, comment="Включён ли звук уведомлений")

    # ─── Статусы ───
    is_active = Column(Boolean, default=True, comment="Активен ли аккаунт")
    is_admin = Column(Boolean, default=False, comment="Является ли администратором")

    # ─── Временные метки ───
    created_at = Column(DateTime, default=datetime.utcnow, comment="Дата регистрации")
    updated_at = Column(
        DateTime, default=datetime.utcnow,
        onupdate=datetime.utcnow, comment="Дата последнего обновления"
    )

    # ─── Связи ───
    company_memberships = relationship(
        "CompanyMember", back_populates="user",
        cascade="all, delete-orphan"
    )
    notifications = relationship(
        "Notification", back_populates="user",
        cascade="all, delete-orphan"
    )
    # Декларации, созданные пользователем
    declarations = relationship(
        "Declaration", back_populates="user",
        foreign_keys="Declaration.user_id"
    )
    # Сертификаты, созданные декларантом
    created_certificates = relationship(
        "Certificate", back_populates="declarant_user",
        foreign_keys="Certificate.declarant_user_id"
    )
    # Сертификаты, назначенные сертификатчику
    assigned_certificates = relationship(
        "Certificate", back_populates="assigned_user",
        foreign_keys="Certificate.assigned_user_id"
    )
    # Задачи, созданные пользователем
    created_tasks = relationship(
        "Task", back_populates="creator_user",
        foreign_keys="Task.creator_user_id"
    )
    # Задачи, назначенные пользователю
    assigned_tasks = relationship(
        "Task", back_populates="target_user",
        foreign_keys="Task.target_user_id"
    )
    # Документы загруженные
    documents = relationship("Document", back_populates="user")
    # Клиенты добавленные
    clients = relationship("Client", back_populates="user")

    def __repr__(self):
        return f"<User(id={self.id}, name='{self.full_name}', email='{self.email}')>"


class AdminCode(Base):
    """
    Одноразовый код для входа администратора.
    Генерируется каждые 24 часа и отправляется в Telegram.
    """
    __tablename__ = "admin_codes"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(50), nullable=False, comment="Код для входа")
    created_at = Column(DateTime, default=datetime.utcnow, comment="Дата создания")
    expires_at = Column(DateTime, nullable=False, comment="Дата истечения")
    is_used = Column(Boolean, default=False, comment="Был ли код использован")

    def __repr__(self):
        return f"<AdminCode(id={self.id}, expires_at='{self.expires_at}')>"