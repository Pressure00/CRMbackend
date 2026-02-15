"""
Модели документов и папок.

Document — загруженный файл любого формата.
Folder — папка для группировки файлов, с настройками доступа.
FolderAccess — доступ конкретного пользователя к приватной папке.
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, BigInteger, DateTime,
    ForeignKey, UniqueConstraint
)
from sqlalchemy.orm import relationship
from app.database import Base


class Folder(Base):
    """
    Папка для группировки документов.
    Может быть приватной (видна только создателю и выбранным пользователям)
    или общедоступной (видна всем сотрудникам фирмы).
    """
    __tablename__ = "folders"

    id = Column(Integer, primary_key=True, index=True)

    name = Column(String(255), nullable=False, comment="Название папки")
    parent_folder_id = Column(
        Integer, ForeignKey("folders.id", ondelete="CASCADE"),
        nullable=True, index=True,
        comment="Родительская папка (для вложенности)"
    )

    # ─── Принадлежность ───
    company_id = Column(
        Integer, ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    user_id = Column(
        Integer, ForeignKey("users.id"),
        nullable=False,
        comment="Создатель папки"
    )

    # ─── Доступность ───
    access_type = Column(
        String(50), default="public",
        comment="Тип доступа: private, public"
    )

    # ─── Привязка к клиенту ───
    client_id = Column(
        Integer, ForeignKey("clients.id", ondelete="SET NULL"),
        nullable=True,
        comment="Привязанный клиент"
    )

    # ─── Временные метки ───
    created_at = Column(DateTime, default=datetime.utcnow)

    # ─── Связи ───
    company = relationship("Company", back_populates="folders")
    creator = relationship("User")
    client = relationship("Client", backref="folders")
    parent_folder = relationship(
        "Folder", remote_side=[id], backref="subfolders"
    )
    documents = relationship(
        "Document", back_populates="folder",
        cascade="all, delete-orphan"
    )
    access_list = relationship(
        "FolderAccess", back_populates="folder",
        cascade="all, delete-orphan"
    )

    def __repr__(self):
        return f"<Folder(id={self.id}, name='{self.name}', access='{self.access_type}')>"


class Document(Base):
    """
    Загруженный файл любого формата.
    Может принадлежать папке, быть привязан к клиенту.
    """
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)

    # ─── Данные файла ───
    filename = Column(
        String(255), nullable=False,
        comment="Сохранённое имя файла (уникальное)"
    )
    original_filename = Column(
        String(255), nullable=False,
        comment="Оригинальное имя файла"
    )
    file_path = Column(
        String(500), nullable=False,
        comment="Полный путь к файлу"
    )
    file_size = Column(
        BigInteger, nullable=True,
        comment="Размер файла в байтах"
    )
    mime_type = Column(
        String(100), nullable=True,
        comment="MIME-тип файла"
    )

    # ─── Расположение ───
    folder_id = Column(
        Integer, ForeignKey("folders.id", ondelete="SET NULL"),
        nullable=True, index=True,
        comment="Папка"
    )

    # ─── Принадлежность ───
    company_id = Column(
        Integer, ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    user_id = Column(
        Integer, ForeignKey("users.id"),
        nullable=False,
        comment="Загрузивший пользователь"
    )

    # ─── Привязка к клиенту ───
    client_id = Column(
        Integer, ForeignKey("clients.id", ondelete="SET NULL"),
        nullable=True,
        comment="Привязанный клиент"
    )

    # ─── Временные метки ───
    created_at = Column(DateTime, default=datetime.utcnow)

    # ─── Связи ───
    folder = relationship("Folder", back_populates="documents")
    company = relationship("Company", back_populates="documents")
    user = relationship("User", back_populates="documents")
    client = relationship("Client", backref="documents")

    def __repr__(self):
        return (
            f"<Document(id={self.id}, "
            f"name='{self.original_filename}')>"
        )


class FolderAccess(Base):
    """
    Доступ к приватной папке для конкретного пользователя.
    Используется когда папка помечена как 'private'.
    """
    __tablename__ = "folder_access"

    id = Column(Integer, primary_key=True, index=True)
    folder_id = Column(
        Integer, ForeignKey("folders.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False
    )

    # ─── Уникальность ───
    __table_args__ = (
        UniqueConstraint('folder_id', 'user_id', name='uq_folder_user'),
    )

    # ─── Связи ───
    folder = relationship("Folder", back_populates="access_list")
    user = relationship("User")

    def __repr__(self):
        return (
            f"<FolderAccess(folder_id={self.folder_id}, "
            f"user_id={self.user_id})>"
        )