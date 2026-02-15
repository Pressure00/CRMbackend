"""
Импорт всех моделей для регистрации в SQLAlchemy.
Этот файл гарантирует, что все модели загружены при создании таблиц.
"""

from app.models.user import User, AdminCode
from app.models.company import Company, CompanyMember
from app.models.declaration import (
    Declaration, DeclarationVehicle,
    DeclarationAttachment, DeclarationGroup
)
from app.models.certificate import (
    Certificate, CertificateFile, CertificateAttachment,
    CertificateAction, CertificateDeclaration
)
from app.models.task import Task, TaskAttachment, TaskHistory
from app.models.document import Document, Folder, FolderAccess
from app.models.client import Client, ClientAccess
from app.models.partnership import Partnership
from app.models.request import Request, Notification

__all__ = [
    "User", "AdminCode",
    "Company", "CompanyMember",
    "Declaration", "DeclarationVehicle",
    "DeclarationAttachment", "DeclarationGroup",
    "Certificate", "CertificateFile", "CertificateAttachment",
    "CertificateAction", "CertificateDeclaration",
    "Task", "TaskAttachment", "TaskHistory",
    "Document", "Folder", "FolderAccess",
    "Client", "ClientAccess",
    "Partnership",
    "Request", "Notification",
]