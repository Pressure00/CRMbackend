"""
Модели клиентов.

Client — клиент фирмы (контрагент).
ClientAccess — доступ к приватному клиенту для конкретного пользователя.
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, DateTime, Text,
    ForeignKey, UniqueConstraint
)
from sqlalchemy.orm import relationship
from app.database import Base


class Client(Base):
    """
    Клиент (контрагент) фирмы.
    Может быть общедоступным для всех сотрудников фирмы
    или приватным (видим только создателю и выбранным пользователям).
    """
    __tablename__ = "clients"

    id = Column(Integer, primary_key=True, index=True)

    # ─── Данные клиента ───
    company_name = Column(
        String(255), nullable=False,
        comment="Название фирмы клиента"
    )
    inn = Column(
        String(20), nullable=True,
        comment="ИНН фирмы клиента"
    )
    director_name = Column(
        String(255), nullable=True,
        comment="Имя директора клиента"
    )

    # ─── Доступность ───
    access_type = Column(
        String(50), default="public",
        comment="Тип доступа: private, public"
    )

    # ─── Примечание ───
    note = Column(Text, nullable=True, comment="Примечание")

    # ─── Принадлежность ───
    company_id = Column(
        Integer, ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False, index=True,
        comment="Фирма, добавившая клиента"
    )
    user_id = Column(
        Integer, ForeignKey("users.id"),
        nullable=False,
        comment="Сотрудник, добавивший клиента"
    )

    # ─── Временные метки ───
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # ─── Связи ───
    company = relationship("Company", back_populates="clients")
    user = relationship("User", back_populates="clients")
    access_list = relationship(
        "ClientAccess", back_populates="client",
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return (
            f"<Client(id={self.id}, name='{self.company_name}', "
            f"access='{self.access_type}')>"
        )


class ClientAccess(Base):
    """
    Доступ к приватному клиенту для конкретного пользователя.
    Используется когда клиент помечен как 'private'.
    """
    __tablename__ = "client_access"

    id = Column(Integer, primary_key=True, index=True)
    client_id = Column(
        Integer, ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    )

    # ─── Уникальность ───
    __table_args__ = (
        UniqueConstraint('client_id', 'user_id', name='uq_client_user'),
    )

    # ─── Связи ───
    client = relationship("Client", back_populates="access_list")
    user = relationship("User")

    def __repr__(self):
        return (
            f"<ClientAccess(client_id={self.client_id}, "
            f"user_id={self.user_id})>"
        )