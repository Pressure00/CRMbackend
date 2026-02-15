"""
Модели деклараций.

Declaration — таможенная декларация.
DeclarationVehicle — транспорт, привязанный к декларации.
DeclarationAttachment — файлы/папки из раздела Документы, прикреплённые к декларации.
DeclarationGroup — группа (папка) деклараций.
"""

from datetime import datetime, date
from sqlalchemy import (
    Column, Integer, String, Date, DateTime, Text,
    ForeignKey
)
from sqlalchemy.orm import relationship
from app.database import Base


class DeclarationGroup(Base):
    """Группа для объединения нескольких деклараций."""
    __tablename__ = "declaration_groups"

    id = Column(Integer, primary_key=True, index=True)
    name = Column(String(255), nullable=False, comment="Название группы")
    company_id = Column(
        Integer, ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    created_at = Column(DateTime, default=datetime.utcnow)

    # ─── Связи ───
    company = relationship("Company", back_populates="declaration_groups")
    declarations = relationship("Declaration", back_populates="group")

    def __repr__(self):
        return f"<DeclarationGroup(id={self.id}, name='{self.name}')>"


class Declaration(Base):
    """
    Таможенная декларация.
    Номер отображается: {post_number}/{send_date}/{declaration_number}
    Пример: 26001/22.12.2025/0010722
    """
    __tablename__ = "declarations"

    id = Column(Integer, primary_key=True, index=True)

    # ─── Номер декларации ───
    post_number = Column(
        String(5), nullable=False,
        comment="Номер поста (5 цифр)"
    )
    send_date = Column(
        Date, nullable=False,
        comment="Дата отправки"
    )
    declaration_number = Column(
        String(7), nullable=False,
        comment="Номер декларации (7 цифр)"
    )
    display_number = Column(
        String(100), nullable=False,
        comment="Отображаемый номер: 26001/22.12.2025/0010722"
    )

    # ─── Данные декларации ───
    client_id = Column(
        Integer, ForeignKey("clients.id"),
        nullable=False, index=True,
        comment="Клиент"
    )
    regime = Column(
        String(20), nullable=False,
        comment="Режим декларации (ЭК/10, ИМ/40 и т.д.)"
    )
    note = Column(Text, nullable=True, comment="Примечание")

    # ─── Принадлежность ───
    company_id = Column(
        Integer, ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False, index=True,
        comment="Фирма"
    )
    user_id = Column(
        Integer, ForeignKey("users.id"),
        nullable=False, index=True,
        comment="Владелец/создатель декларации"
    )
    group_id = Column(
        Integer, ForeignKey("declaration_groups.id", ondelete="SET NULL"),
        nullable=True, index=True,
        comment="Группа деклараций"
    )

    # ─── Временные метки ───
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # ─── Связи ───
    client = relationship("Client", backref="declarations")
    company = relationship("Company", back_populates="declarations")
    user = relationship("User", back_populates="declarations")
    group = relationship("DeclarationGroup", back_populates="declarations")
    vehicles = relationship(
        "DeclarationVehicle", back_populates="declaration",
        cascade="all, delete-orphan"
    )
    attachments = relationship(
        "DeclarationAttachment", back_populates="declaration",
        cascade="all, delete-orphan"
    )
    # Связь с сертификатами через CertificateDeclaration
    certificate_links = relationship(
        "CertificateDeclaration", back_populates="declaration",
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<Declaration(id={self.id}, display='{self.display_number}')>"


class DeclarationVehicle(Base):
    """Транспортное средство, привязанное к декларации."""
    __tablename__ = "declaration_vehicles"

    id = Column(Integer, primary_key=True, index=True)
    declaration_id = Column(
        Integer, ForeignKey("declarations.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    vehicle_type = Column(
        String(50), nullable=False,
        comment="Тип транспорта (30/АВТО и т.д.)"
    )
    vehicle_number = Column(
        String(100), nullable=False,
        comment="Номер транспорта"
    )

    # ─── Связи ───
    declaration = relationship("Declaration", back_populates="vehicles")

    def __repr__(self):
        return (
            f"<DeclarationVehicle(type='{self.vehicle_type}', "
            f"number='{self.vehicle_number}')>"
        )


class DeclarationAttachment(Base):
    """
    Прикреплённые файлы/папки из раздела Документы к декларации.
    Может быть либо документ, либо папка.
    """
    __tablename__ = "declaration_attachments"

    id = Column(Integer, primary_key=True, index=True)
    declaration_id = Column(
        Integer, ForeignKey("declarations.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    document_id = Column(
        Integer, ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=True,
        comment="Прикреплённый файл"
    )
    folder_id = Column(
        Integer, ForeignKey("folders.id", ondelete="CASCADE"),
        nullable=True,
        comment="Прикреплённая папка"
    )

    # ─── Связи ───
    declaration = relationship("Declaration", back_populates="attachments")
    document = relationship("Document")
    folder = relationship("Folder")

    def __repr__(self):
        return (
            f"<DeclarationAttachment(decl_id={self.declaration_id}, "
            f"doc_id={self.document_id}, folder_id={self.folder_id})>"
        )