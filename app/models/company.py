"""
Модели компании и членства в компании.

Company — фирма (декларант или сертификатчик).
CompanyMember — связь пользователя с фирмой, включая роль.
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Boolean, DateTime, ForeignKey,
    UniqueConstraint
)
from sqlalchemy.orm import relationship
from app.database import Base


class Company(Base):
    __tablename__ = "companies"

    id = Column(Integer, primary_key=True, index=True)

    # ─── Основные данные ───
    name = Column(String(255), nullable=False, comment="Название фирмы")
    inn = Column(
        String(9), unique=True, nullable=False,
        index=True, comment="ИНН фирмы (9 цифр)"
    )
    activity_type = Column(
        String(50), nullable=False,
        comment="Тип деятельности: declarant или certification"
    )

    # ─── Статусы ───
    is_active = Column(
        Boolean, default=False,
        comment="Активирована ли фирма (после одобрения админом)"
    )
    is_blocked = Column(
        Boolean, default=False,
        comment="Заблокирована ли фирма"
    )

    # ─── Временные метки ───
    created_at = Column(DateTime, default=datetime.utcnow)

    # ─── Связи ───
    members = relationship(
        "CompanyMember", back_populates="company",
        cascade="all, delete-orphan"
    )
    # Декларации фирмы
    declarations = relationship("Declaration", back_populates="company")
    # Сертификаты, отправленные декларантами этой фирмы
    declarant_certificates = relationship(
        "Certificate", back_populates="declarant_company",
        foreign_keys="Certificate.declarant_company_id"
    )
    # Сертификаты, назначенные сертификатчикам этой фирмы
    certifier_certificates = relationship(
        "Certificate", back_populates="certifier_company",
        foreign_keys="Certificate.certifier_company_id"
    )
    # Задачи для этой фирмы
    target_tasks = relationship(
        "Task", back_populates="target_company",
        foreign_keys="Task.target_company_id"
    )
    # Задачи от этой фирмы
    created_tasks = relationship(
        "Task", back_populates="creator_company",
        foreign_keys="Task.creator_company_id"
    )
    # Документы фирмы
    documents = relationship("Document", back_populates="company")
    # Папки фирмы
    folders = relationship("Folder", back_populates="company")
    # Клиенты фирмы
    clients = relationship("Client", back_populates="company")
    # Группы деклараций
    declaration_groups = relationship("DeclarationGroup", back_populates="company")

    # Партнёрства (инициированные этой фирмой)
    partnerships_as_requester = relationship(
        "Partnership", back_populates="requester_company",
        foreign_keys="Partnership.requester_company_id"
    )
    # Партнёрства (полученные этой фирмой)
    partnerships_as_target = relationship(
        "Partnership", back_populates="target_company",
        foreign_keys="Partnership.target_company_id"
    )

    def __repr__(self):
        return f"<Company(id={self.id}, name='{self.name}', inn='{self.inn}')>"


class CompanyMember(Base):
    """
    Членство пользователя в фирме.
    Один пользователь может быть членом только одной фирмы.
    """
    __tablename__ = "company_members"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    company_id = Column(
        Integer, ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False, index=True
    )

    # ─── Роль в фирме ───
    role = Column(
        String(50), default="employee",
        comment="Роль: director, senior, employee"
    )

    # ─── Статусы ───
    is_active = Column(
        Boolean, default=False,
        comment="Активен ли в фирме (после одобрения)"
    )
    is_blocked = Column(
        Boolean, default=False,
        comment="Заблокирован ли в фирме"
    )

    # ─── Временные метки ───
    joined_at = Column(DateTime, default=datetime.utcnow)

    # ─── Уникальность: один пользователь — одна фирма ───
    __table_args__ = (
        UniqueConstraint('user_id', 'company_id', name='uq_user_company'),
    )

    # ─── Связи ───
    user = relationship("User", back_populates="company_memberships")
    company = relationship("Company", back_populates="members")

    def __repr__(self):
        return (
            f"<CompanyMember(user_id={self.user_id}, "
            f"company_id={self.company_id}, role='{self.role}')>"
        )