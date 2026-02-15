"""
Модели запросов и уведомлений.
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, DateTime, Text,
    Boolean, ForeignKey, JSON
)
from sqlalchemy.orm import relationship
from app.database import Base


class Request(Base):
    __tablename__ = "requests"

    id = Column(Integer, primary_key=True, index=True)

    type = Column(String(50), nullable=False, index=True)
    status = Column(String(50), default="pending", index=True)

    from_user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    from_company_id = Column(
        Integer, ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=True
    )
    to_user_id = Column(
        Integer, ForeignKey("users.id", ondelete="SET NULL"),
        nullable=True
    )
    to_company_id = Column(
        Integer, ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=True
    )

    data = Column(JSON, nullable=True)
    note = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    # ─── Связи ───
    from_user = relationship("User", foreign_keys=[from_user_id], backref="sent_requests")
    from_company = relationship("Company", foreign_keys=[from_company_id])
    to_user = relationship("User", foreign_keys=[to_user_id], backref="received_requests")
    to_company = relationship("Company", foreign_keys=[to_company_id])

    def __repr__(self):
        return f"<Request(id={self.id}, type='{self.type}', status='{self.status}')>"


class Notification(Base):
    __tablename__ = "notifications"

    id = Column(Integer, primary_key=True, index=True)

    user_id = Column(
        Integer, ForeignKey("users.id", ondelete="CASCADE"),
        nullable=False, index=True
    )

    type = Column(String(50), nullable=False)
    title = Column(String(500), nullable=False)
    message = Column(Text, nullable=True)
    is_read = Column(Boolean, default=False)
    data = Column(JSON, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)

    user = relationship("User", back_populates="notifications")

    def __repr__(self):
        return f"<Notification(id={self.id}, user_id={self.user_id}, type='{self.type}')>"