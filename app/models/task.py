"""
Модели задач.

Task — задача, создаваемая сотрудником и назначаемая другому.
TaskAttachment — прикреплённые документы, декларации, сертификаты.
TaskHistory — история изменений статуса/приоритета задачи.
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, Date, DateTime, Text,
    ForeignKey
)
from sqlalchemy.orm import relationship
from app.database import Base


class Task(Base):
    """
    Задача.
    Может быть назначена сотруднику своей фирмы или партнёрской.
    """
    __tablename__ = "tasks"

    id = Column(Integer, primary_key=True, index=True)

    # ─── Кому назначена ───
    target_company_id = Column(
        Integer, ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    target_user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True
    )

    # ─── Данные задачи ───
    title = Column(String(500), nullable=False, comment="Название задачи")
    note = Column(Text, nullable=True, comment="Примечание")
    priority = Column(
        String(50), nullable=False, default="normal",
        comment="Приоритет: urgent, high, normal"
    )
    status = Column(
        String(50), nullable=False, default="new",
        comment="Статус: new, in_progress, waiting, on_review, "
                "completed, cancelled, frozen"
    )
    deadline = Column(Date, nullable=False, comment="Дедлайн")

    # ─── Создатель ───
    creator_company_id = Column(
        Integer, ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    creator_user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True
    )

    # ─── Временные метки ───
    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(
        DateTime, default=datetime.utcnow, onupdate=datetime.utcnow
    )

    # ─── Связи ───
    target_company = relationship(
        "Company", back_populates="target_tasks",
        foreign_keys=[target_company_id]
    )
    target_user = relationship(
        "User", back_populates="assigned_tasks",
        foreign_keys=[target_user_id]
    )
    creator_company = relationship(
        "Company", back_populates="created_tasks",
        foreign_keys=[creator_company_id]
    )
    creator_user = relationship(
        "User", back_populates="created_tasks",
        foreign_keys=[creator_user_id]
    )
    attachments = relationship(
        "TaskAttachment", back_populates="task",
        cascade="all, delete-orphan"
    )
    history = relationship(
        "TaskHistory", back_populates="task",
        cascade="all, delete-orphan",
        order_by="TaskHistory.created_at.desc()"
    )

    def __repr__(self):
        return (
            f"<Task(id={self.id}, title='{self.title}', "
            f"status='{self.status}')>"
        )


class TaskAttachment(Base):
    """
    Прикреплённые к задаче объекты.
    Может быть документ, папка, декларация или сертификат.
    """
    __tablename__ = "task_attachments"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(
        Integer, ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    # Один из следующих должен быть заполнен
    document_id = Column(
        Integer, ForeignKey("documents.id", ondelete="CASCADE"),
        nullable=True
    )
    folder_id = Column(
        Integer, ForeignKey("folders.id", ondelete="CASCADE"),
        nullable=True
    )
    declaration_id = Column(
        Integer, ForeignKey("declarations.id", ondelete="CASCADE"),
        nullable=True
    )
    certificate_id = Column(
        Integer, ForeignKey("certificates.id", ondelete="CASCADE"),
        nullable=True
    )

    # ─── Связи ───
    task = relationship("Task", back_populates="attachments")
    document = relationship("Document")
    folder = relationship("Folder")
    declaration = relationship("Declaration")
    certificate = relationship("Certificate")

    def __repr__(self):
        return f"<TaskAttachment(task_id={self.task_id})>"


class TaskHistory(Base):
    """
    История изменений задачи.
    Фиксирует каждое изменение статуса, приоритета и т.д.
    """
    __tablename__ = "task_history"

    id = Column(Integer, primary_key=True, index=True)
    task_id = Column(
        Integer, ForeignKey("tasks.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    field = Column(
        String(100), nullable=False,
        comment="Изменённое поле: status, priority и т.д."
    )
    old_value = Column(String(255), nullable=True, comment="Старое значение")
    new_value = Column(String(255), nullable=False, comment="Новое значение")
    user_id = Column(
        Integer, ForeignKey("users.id"),
        nullable=False,
        comment="Кто внёс изменение"
    )
    created_at = Column(DateTime, default=datetime.utcnow)

    # ─── Связи ───
    task = relationship("Task", back_populates="history")
    user = relationship("User")

    def __repr__(self):
        return (
            f"<TaskHistory(task_id={self.task_id}, "
            f"field='{self.field}', {self.old_value} → {self.new_value})>"
        )