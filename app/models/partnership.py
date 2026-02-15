"""
Модель партнёрства.
"""

from datetime import datetime
from sqlalchemy import (
    Column, Integer, String, DateTime, Text,
    ForeignKey, UniqueConstraint
)
from sqlalchemy.orm import relationship
from app.database import Base


class Partnership(Base):
    __tablename__ = "partnerships"

    id = Column(Integer, primary_key=True, index=True)

    requester_company_id = Column(
        Integer, ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False, index=True
    )
    target_company_id = Column(
        Integer, ForeignKey("companies.id", ondelete="CASCADE"),
        nullable=False, index=True
    )

    status = Column(String(50), default="pending")
    note = Column(Text, nullable=True)

    created_at = Column(DateTime, default=datetime.utcnow)
    updated_at = Column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)

    __table_args__ = (
        UniqueConstraint('requester_company_id', 'target_company_id', name='uq_partnership'),
    )

    requester_company = relationship(
        "Company", back_populates="partnerships_as_requester",
        foreign_keys=[requester_company_id]
    )
    target_company = relationship(
        "Company", back_populates="partnerships_as_target",
        foreign_keys=[target_company_id]
    )