"""
Роутер дашборда.

GET /declarant — дашборд для декларантов
GET /certifier — дашборд для сертификатчиков
"""

from fastapi import APIRouter, Depends, Query
from sqlalchemy.orm import Session
from sqlalchemy import func
from typing import Optional, Tuple
from datetime import date, datetime

from app.database import get_db
from app.dependencies.auth import get_current_company_member
from app.models.user import User
from app.models.company import Company, CompanyMember
from app.models.declaration import Declaration
from app.models.certificate import Certificate
from app.models.task import Task
from app.schemas.dashboard import (
    DashboardDeclarant, DashboardCertifier, DashboardFilter,
    DeclarationShortDash, CertificateShortDash
)

router = APIRouter()


@router.get("/declarant", response_model=DashboardDeclarant)
def declarant_dashboard(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    user_id: Optional[int] = None,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """
    Дашборд для декларантов.

    Директор может видеть статистику любого сотрудника (user_id)
    или общую статистику (user_id=None).
    """
    current_user, membership, company = data

    # Определяем чьи данные показывать
    target_user_id = None

    if user_id and membership.role in ("director", "senior"):
        # Директор/ста��ший смотрит конкретного сотрудника
        target_user_id = user_id
    elif user_id and membership.role == "employee":
        # Сотрудник может видеть только свои
        target_user_id = current_user.id
    else:
        if membership.role in ("director", "senior") and user_id is None:
            target_user_id = None  # Общая статистика
        else:
            target_user_id = current_user.id

    today = date.today()

    # ─── Фильтры по дате ───
    def apply_date_filter(query, date_field):
        if date_from:
            query = query.filter(date_field >= date_from)
        if date_to:
            query = query.filter(date_field <= date_to)
        return query

    # ─── Задачи ───
    task_query = db.query(Task).filter(
        Task.creator_company_id == company.id
    )
    if target_user_id:
        task_query = task_query.filter(
            (Task.creator_user_id == target_user_id) |
            (Task.target_user_id == target_user_id)
        )
    task_query = apply_date_filter(task_query, Task.created_at)

    active_tasks = task_query.filter(
        Task.status.in_(["new", "in_progress", "waiting", "on_review"])
    ).count()

    completed_tasks = task_query.filter(
        Task.status == "completed"
    ).count()

    overdue_tasks = task_query.filter(
        Task.deadline < today,
        Task.status.notin_(["completed", "cancelled"])
    ).count()

    # ─── Декларации ───
    decl_query = db.query(Declaration).filter(
        Declaration.company_id == company.id
    )
    if target_user_id:
        decl_query = decl_query.filter(Declaration.user_id == target_user_id)
    decl_query = apply_date_filter(decl_query, Declaration.created_at)

    sent_declarations = decl_query.count()

    # ─── Сертификаты (отправленные сертификатчикам) ───
    cert_query = db.query(Certificate).filter(
        Certificate.declarant_company_id == company.id
    )
    if target_user_id:
        cert_query = cert_query.filter(
            Certificate.declarant_user_id == target_user_id
        )
    cert_query = apply_date_filter(cert_query, Certificate.created_at)

    in_progress_certs = cert_query.filter(
        Certificate.status.in_(["in_progress", "waiting_payment", "on_review"])
    ).count()

    completed_certs = cert_query.filter(
        Certificate.status == "completed"
    ).count()

    overdue_certs = cert_query.filter(
        Certificate.deadline < today,
        Certificate.status.notin_(["completed", "rejected"])
    ).count()

    # ─── Последние 10 деклараций ───
    recent_decls = decl_query.order_by(
        Declaration.created_at.desc()
    ).limit(10).all()

    recent_declarations = []
    for d in recent_decls:
        client_name = None
        if d.client:
            client_name = d.client.company_name
        recent_declarations.append(DeclarationShortDash(
            id=d.id,
            display_number=d.display_number,
            client_name=client_name,
            regime=d.regime,
            created_at=d.created_at
        ))

    # ─── Последние 10 сертификатов ───
    recent_certs_q = cert_query.order_by(
        Certificate.created_at.desc()
    ).limit(10).all()

    recent_certificates = []
    for c in recent_certs_q:
        client_name = None
        if c.client:
            client_name = c.client.company_name
        certifier_name = None
        if c.certifier_company:
            certifier_name = c.certifier_company.name
        recent_certificates.append(CertificateShortDash(
            id=c.id,
            certificate_type=c.certificate_type,
            certificate_number=c.certificate_number,
            status=c.status,
            deadline=c.deadline,
            certifier_company_name=certifier_name,
            send_date=c.send_date
        ))

    # Имя выбранного сотрудника
    selected_user_name = None
    if target_user_id:
        sel_user = db.query(User).filter(User.id == target_user_id).first()
        if sel_user:
            selected_user_name = sel_user.full_name

    return DashboardDeclarant(
        active_tasks=active_tasks,
        completed_tasks=completed_tasks,
        overdue_tasks=overdue_tasks,
        sent_declarations=sent_declarations,
        in_progress_certificates=in_progress_certs,
        completed_certificates=completed_certs,
        overdue_certificates=overdue_certs,
        recent_declarations=recent_declarations,
        recent_certificates=recent_certificates,
        date_from=date_from,
        date_to=date_to,
        selected_user_id=target_user_id,
        selected_user_name=selected_user_name
    )


@router.get("/certifier", response_model=DashboardCertifier)
def certifier_dashboard(
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    user_id: Optional[int] = None,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """
    Дашборд для сертификатчиков.

    Директор может видеть статистику любого сотрудника
    или общую статистику.
    """
    current_user, membership, company = data

    # Определяем чьи данные
    target_user_id = None
    if user_id and membership.role in ("director", "senior"):
        target_user_id = user_id
    elif membership.role == "employee":
        target_user_id = current_user.id
    else:
        if user_id is None and membership.role in ("director", "senior"):
            target_user_id = None
        else:
            target_user_id = current_user.id

    today = date.today()

    def apply_date_filter(query, date_field):
        if date_from:
            query = query.filter(date_field >= date_from)
        if date_to:
            query = query.filter(date_field <= date_to)
        return query

    # ─── Задачи ───
    task_query = db.query(Task).filter(
        Task.target_company_id == company.id
    )
    if target_user_id:
        task_query = task_query.filter(
            (Task.target_user_id == target_user_id) |
            (Task.creator_user_id == target_user_id)
        )
    task_query = apply_date_filter(task_query, Task.created_at)

    active_tasks = task_query.filter(
        Task.status.in_(["new", "in_progress", "waiting", "on_review"])
    ).count()
    completed_tasks = task_query.filter(Task.status == "completed").count()
    overdue_tasks = task_query.filter(
        Task.deadline < today,
        Task.status.notin_(["completed", "cancelled"])
    ).count()

    # ─── Сертификаты (назначенные этой фирме) ───
    cert_query = db.query(Certificate).filter(
        Certificate.certifier_company_id == company.id
    )
    if target_user_id:
        cert_query = cert_query.filter(
            Certificate.assigned_user_id == target_user_id
        )
    cert_query = apply_date_filter(cert_query, Certificate.created_at)

    in_progress = cert_query.filter(
        Certificate.status.in_(["in_progress", "waiting_payment", "on_review"])
    ).count()
    completed = cert_query.filter(Certificate.status == "completed").count()
    overdue = cert_query.filter(
        Certificate.deadline < today,
        Certificate.status.notin_(["completed", "rejected"])
    ).count()

    # ─── Последние 10 выполняемых ───
    recent_in_progress = cert_query.filter(
        Certificate.status.in_(["in_progress", "waiting_payment", "on_review"])
    ).order_by(Certificate.created_at.desc()).limit(10).all()

    recent_ip = []
    for c in recent_in_progress:
        decl_name = None
        if c.declarant_company:
            decl_name = c.declarant_company.name
        recent_ip.append(CertificateShortDash(
            id=c.id,
            certificate_type=c.certificate_type,
            certificate_number=c.certificate_number,
            status=c.status,
            deadline=c.deadline,
            declarant_company_name=decl_name,
            send_date=c.send_date
        ))

    # ─── Последние 10 просроченных ───
    recent_overdue = cert_query.filter(
        Certificate.deadline < today,
        Certificate.status.notin_(["completed", "rejected"])
    ).order_by(Certificate.deadline.asc()).limit(10).all()

    recent_od = []
    for c in recent_overdue:
        decl_name = None
        if c.declarant_company:
            decl_name = c.declarant_company.name
        recent_od.append(CertificateShortDash(
            id=c.id,
            certificate_type=c.certificate_type,
            certificate_number=c.certificate_number,
            status=c.status,
            deadline=c.deadline,
            declarant_company_name=decl_name,
            send_date=c.send_date
        ))

    selected_user_name = None
    if target_user_id:
        sel = db.query(User).filter(User.id == target_user_id).first()
        if sel:
            selected_user_name = sel.full_name

    return DashboardCertifier(
        active_tasks=active_tasks,
        completed_tasks=completed_tasks,
        overdue_tasks=overdue_tasks,
        in_progress_certificates=in_progress,
        completed_certificates=completed,
        overdue_certificates=overdue,
        recent_in_progress=recent_ip,
        recent_overdue=recent_od,
        date_from=date_from,
        date_to=date_to,
        selected_user_id=target_user_id,
        selected_user_name=selected_user_name
    )