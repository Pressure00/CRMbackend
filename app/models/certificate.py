"""
Модели сертификатов.

Certificate — сертификат (заявка от декларанта к сертификатчику).
CertificateFile — файлы прикреплённые к сертификату (проверка, оплата и т.д.).
CertificateAttachment — файлы/папки из раздела Документы.
CertificateAction — лог всех действий по сертификату.
CertificateDeclaration — связь сертификата с декларациями (многие-ко-многим).
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Date, DateTime, Text,
    Boolean, ForeignKey
)
from sqlalchemy.orm import relationship
from app.database import Base


class Certificate(Base):
    """
    Сертификат.
    Создаётся декларантом, обрабатывается сертификатчиком.
    """
    __tablename__ = "certificates"

    id = Column(Integer, primary_key=True, index=True)

    # ─── Фирма сертификатчика ───
    certifier_company_id = Column(
        Integer, ForeignKey("companies.id", ondelete="SET NULL"),
        nullable=True
    )
    is_self = Column(
        Boolean, default=False,
        comment="Сертификат для себя (без сертификатчика)"
    )

    # ─── Данные сертификата ───
    certificate_type = Column(
        String(255), nullable=False,
        comment="Тип сертификата (вводится пользователем)"
    )
    deadline = Column(
        Date, nullable=False,
        comment="Срок выполнения сертификата"
    )
    certificate_number = Column(
        String(255), nullable=True,
        comment="Номер сертификата"
    )
    is_number_by_certifier = Column(
        Boolean, default=False,
        comment="Номер заполнит сертификатчик"
    )

    # ─── Клиент ───
    client_id = Column(
        Integer, ForeignKey("clients.id", ondelete="CASCADE"),
        nullable=False, index=True
    )

    # ─── Примечание ───
    note = Column(Text, nullable=True)

    # ─── Декларант (создатель) ───
    declarant_company_id = Column(
        Integer, ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    declarant_user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True
    )

    # ─── Сертификатчик (назначенный) ───
    assigned_user_id = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True, index=True
    )

    # ─── Статус ───
    status = Column(
        String(50), default="in_progress",
        comment="Статус: in_progress, waiting_payment, on_review, "
                "review_confirmed, payment_confirmed, completed, rejected"
    )
    rejection_note = Column(
        Text, nullable=True,
        comment="Причина отклонения"
    )

    # ─── Дата отправки (автоматическая) ───
    send_date = Column(
        DateTime, default=datetime.utcnow,
        comment="Дата отправки (автоматическая, неизменяемая)"
    )

    # ─── Временные метки ───
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # ─── Связи ───
    certifier_company = relationship(
        "Company", back_populates="certifier_certificates",
        foreign_keys=[certifier_company_id]
    )
    declarant_company = relationship(
        "Company", back_populates="declarant_certificates",
        foreign_keys=[declarant_company_id]
    )
    declarant_user = relationship(
        "User", back_populates="created_certificates",
        foreign_keys=[declarant_user_id]
    )
    assigned_user = relationship(
        "User", back_populates="assigned_certificates",
        foreign_keys=[assigned_user_id]
    )
    client = relationship("Client", backref="certificates")

    # Файлы (проверка, оплата, завершённый)
    files = relationship(
        "CertificateFile", back_populates="certificate",
        cascade="all, delete-orphan"
    )
    # Прикреплённые документы из раздела Документы
    attachments = relationship(
        "CertificateAttachment", back_populates="certificate",
        cascade="all, delete-orphan"
    )
    # Связь с декларациями
    declaration_links = relationship(
        "CertificateDeclaration", back_populates="certificate",
        cascade="all, delete-orphan"
    )
    # Лог действий
    actions = relationship(
        "CertificateAction", back_populates="certificate",
        cascade="all, delete-orphan",
        order_by="CertificateAction.created_at.desc()"
    )

    def __repr__(self):
        return (
            f"<Certificate(id={self.id}, type='{self.certificate_type}', "
            f"status='{self.status}')>"
        )


class CertificateFile(Base):
    """
    Файлы, загруженные в процессе работы с сертификатом.
    Типы: general (общий), review (для проверки),
          payment (платёж), completed (завершённый сертификат).
    """
    __tablename__ = "certificate_files"

    id = Column(Integer, primary_key=True, index=True)
    certificate_id = Column(
        Integer, ForeignKey("certificates.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    file_path = Column(String(500), nullable=False, comment="Путь к файлу")
    original_filename = Column(String(255), nullable=False, comment="Оригинальное имя")
    file_type = Column(
        String(50), nullable=False,
        comment="Тип файла: general, review, payment, completed"
    )
    uploaded_by = Column(
        Integer, ForeignKey("users.id"),
        nullable=False,
        comment="Кто загрузил файл"
    )
    created_at = Column(DateTime, default=datetime.utcnow)

    # ─── Связи ───
    certificate = relationship("Certificate", back_populates="files")
    uploader = relationship("User")

    def __repr__(self):
        return (
            f"<CertificateFile(cert_id={self.certificate_id}, "
            f"type='{self.file_type}')>"
        )


class CertificateAttachment(Base):
    """Файлы/папки из раздела Документы, прикреплённые к сертификату."""
    __tablename__ = "certificate_attachments"

    id = Column(Integer, primary_key=True, index=True)
    certificate_id = Column(
        Integer, ForeignKey("certificates.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    document_id = Column(
        Integer, ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=True
    )
    folder_id = Column(
        Integer, ForeignKey("folders.id", ondelete="CASCADE"),
        nullable=True
    )

    # ─── Связи ───
    certificate = relationship("Certificate", back_populates="attachments")
    document = relationship("Document")
    folder = relationship("Folder")


class CertificateAction(Base):
    """
    Лог действий по сертификату.
    Записывает каждое изменение статуса и действие.
    """
    __tablename__ = "certificate_actions"

    id = Column(Integer, primary_key=True, index=True)
    certificate_id = Column(
        Integer, ForeignKey("certificates.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    action = Column(
        String(100), nullable=False,
        comment="Тип действия: status_changed, payment_confirmed, "
                "review_sent, review_confirmed, number_filled и т.д."
    )
    description = Column(Text, nullable=True, comment="Описание действия")
    old_value = Column(String(255), nullable=True, comment="Старое значение")
    new_value = Column(String(255), nullable=True, comment="Новое значение")
    user_id = Column(
        Integer, ForeignKey("users.id"),
        nullable=False
    )
    created_at = Column(DateTime, default=datetime.utcnow)

    # ─── Связи ───
    certificate = relationship("Certificate", back_populates="actions")
    user = relationship("User")

    def __repr__(self):
        return (
            f"<CertificateAction(cert_id={self.certificate_id}, "
            f"action='{self.action}')>"
        )


class CertificateDeclaration(Base):
    """Связь сертификата с декларациями (многие-ко-многим)."""
    __tablename__ = "certificate_declarations"

    id = Column(Integer, primary_key=True, index=True)
    certificate_id = Column(
        Integer, ForeignKey("certificates.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    declaration_id = Column(
        Integer, ForeignKey("declarations.id", ondelete="CASCADE"),
        nullable=False, index=True
    )

    # ─── Связи ───
    certificate = relationship("Certificate", back_populates="declaration_links")
    declaration = relationship("Declaration", back_populates="certificate_links")

    def __repr__(self):
        return (
            f"<CertificateDeclaration(cert={self.certificate_id}, "
            f"decl={self.declaration_id})>"
        )