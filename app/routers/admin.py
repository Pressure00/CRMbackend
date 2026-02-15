"""
Роутер администратора.

Эндпоинты:
- GET /dashboard — дашборд админа
- GET /companies — список фирм
- GET /companies/{id} — детали фирмы
- POST /companies/{id}/block — заблокировать фирму
- POST /companies/{id}/unblock — разблокировать фирму
- DELETE /companies/{id} — удалить фирму
- POST /companies/{id}/message — сообщение директору
- GET /users — список пользователей
- GET /users/{id} — детали пользователя
- POST /users/{id}/block — заблокировать
- POST /users/{id}/unblock — разблокировать
- DELETE /users/{id} — удалить
- POST /users/{id}/message — сообщение
- POST /users/{id}/assign-role — назначить роль
- GET /requests — запросы
- POST /requests/{id}/action — действие по запросу
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import func, extract
from typing import List, Optional
from datetime import datetime, timedelta

from app.database import get_db
from app.dependencies.auth import require_admin
from app.models.user import User
from app.models.company import Company, CompanyMember
from app.models.request import Request, Notification
from app.schemas.company import CompanyAdminView, CompanyResponse
from app.schemas.user import (
    UserAdminView, AssignRoleRequest, AdminMessageRequest
)
from app.schemas.request import RequestResponse, RequestAction
from app.schemas.dashboard import DashboardAdmin, GrowthPoint
from app.services.notification_service import NotificationService
from app.services.telegram_service import telegram_service

router = APIRouter()


# ═══════════════════════════════════════════
# ДАШБОРД АДМИНА
# ═══════════════════════════════════════════

@router.get("/dashboard", response_model=DashboardAdmin)
def admin_dashboard(
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Дашборд администратора.

    Показывает:
    - Количество зарегистрированных компаний
    - Количество зарегистрированных пользователей
    - Линейный график роста
    - Активные запросы
    """
    total_companies = db.query(Company).count()
    total_users = db.query(User).filter(User.is_admin == False).count()
    active_requests = db.query(Request).filter(
        Request.status == "pending"
    ).count()

    # График роста компаний за последние 30 дней
    thirty_days_ago = datetime.utcnow() - timedelta(days=30)

    companies_by_date = db.query(
        func.date(Company.created_at).label("date"),
        func.count(Company.id).label("count")
    ).filter(
        Company.created_at >= thirty_days_ago
    ).group_by(
        func.date(Company.created_at)
    ).order_by("date").all()

    users_by_date = db.query(
        func.date(User.created_at).label("date"),
        func.count(User.id).label("count")
    ).filter(
        User.created_at >= thirty_days_ago,
        User.is_admin == False
    ).group_by(
        func.date(User.created_at)
    ).order_by("date").all()

    companies_growth = [
        GrowthPoint(date=str(row.date), count=row.count)
        for row in companies_by_date
    ]
    users_growth = [
        GrowthPoint(date=str(row.date), count=row.count)
        for row in users_by_date
    ]

    # Последние активные запросы
    recent = db.query(Request).filter(
        Request.status == "pending"
    ).order_by(Request.created_at.desc()).limit(20).all()

    recent_requests = []
    for r in recent:
        from_user = db.query(User).filter(User.id == r.from_user_id).first()
        recent_requests.append({
            "id": r.id,
            "type": r.type,
            "note": r.note,
            "from_user_name": from_user.full_name if from_user else None,
            "created_at": r.created_at.isoformat()
        })

    return DashboardAdmin(
        total_companies=total_companies,
        total_users=total_users,
        active_requests=active_requests,
        companies_growth=companies_growth,
        users_growth=users_growth,
        recent_requests=recent_requests
    )


# ═══════════════════════════════════════════
# ФИРМЫ
# ═══════════════════════════════════════════

@router.get("/companies", response_model=List[CompanyAdminView])
def list_companies(
    search: Optional[str] = None,
    activity_type: Optional[str] = None,
    is_active: Optional[bool] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Список всех фирм"""
    query = db.query(Company)

    if search:
        query = query.filter(
            Company.name.ilike(f"%{search}%") |
            Company.inn.ilike(f"%{search}%")
        )
    if activity_type:
        query = query.filter(Company.activity_type == activity_type)
    if is_active is not None:
        query = query.filter(Company.is_active == is_active)

    companies = query.order_by(Company.created_at.desc()).offset(skip).limit(limit).all()

    result = []
    for company in companies:
        members_count = db.query(CompanyMember).filter(
            CompanyMember.company_id == company.id,
            CompanyMember.is_active == True
        ).count()

        director_member = db.query(CompanyMember).filter(
            CompanyMember.company_id == company.id,
            CompanyMember.role == "director",
            CompanyMember.is_active == True
        ).first()

        director_name = None
        director_phone = None
        if director_member:
            director = db.query(User).filter(
                User.id == director_member.user_id
            ).first()
            if director:
                director_name = director.full_name
                director_phone = director.phone

        result.append(CompanyAdminView(
            id=company.id,
            name=company.name,
            inn=company.inn,
            activity_type=company.activity_type,
            is_active=company.is_active,
            is_blocked=company.is_blocked,
            created_at=company.created_at,
            members_count=members_count,
            director_name=director_name,
            director_phone=director_phone
        ))

    return result


@router.get("/companies/{company_id}")
def get_company_detail(
    company_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Детали фирмы со списком сотрудников"""
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Фирма не найдена"
        )

    members = db.query(CompanyMember).filter(
        CompanyMember.company_id == company_id
    ).all()

    members_data = []
    for m in members:
        user = db.query(User).filter(User.id == m.user_id).first()
        members_data.append({
            "id": m.id,
            "user_id": m.user_id,
            "role": m.role,
            "is_active": m.is_active,
            "is_blocked": m.is_blocked,
            "joined_at": m.joined_at.isoformat() if m.joined_at else None,
            "full_name": user.full_name if user else None,
            "email": user.email if user else None,
            "phone": user.phone if user else None
        })

    return {
        "company": {
            "id": company.id,
            "name": company.name,
            "inn": company.inn,
            "activity_type": company.activity_type,
            "is_active": company.is_active,
            "is_blocked": company.is_blocked,
            "created_at": company.created_at.isoformat()
        },
        "members": members_data
    }


@router.post("/companies/{company_id}/block")
async def block_company(
    company_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Заблокировать фирму.
    Все сотрудники фирмы не смогут войти в аккаунт.
    """
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(status_code=404, detail="Фирма не найдена")

    company.is_blocked = True
    db.commit()

    # Уведомить директора
    director_member = db.query(CompanyMember).filter(
        CompanyMember.company_id == company_id,
        CompanyMember.role == "director"
    ).first()

    if director_member:
        director = db.query(User).filter(
            User.id == director_member.user_id
        ).first()
        if director and director.telegram_chat_id:
            await telegram_service.send_block_notification(
                director.telegram_chat_id,
                reason="Ваша фирма заблокирована администратором CRM"
            )

    return {"message": f"Фирма {company.name} заблокирована"}


@router.post("/companies/{company_id}/unblock")
def unblock_company(
    company_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Разблокировать фирму"""
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(status_code=404, detail="Фирма не найдена")

    company.is_blocked = False
    db.commit()
    return {"message": f"Фирма {company.name} разблокирована"}


@router.delete("/companies/{company_id}")
def delete_company(
    company_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Удалить фирму и все связанные данные.
    Порядок удаления важен из-за foreign key constraints.
    """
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
    from app.models.request import Request as RequestModel

    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(status_code=404, detail="Фирма не найдена")

    company_name = company.name

    try:
        # ─── 1. Удаляем запросы связанные с фирмой ───
        db.query(RequestModel).filter(
            (RequestModel.from_company_id == company_id) |
            (RequestModel.to_company_id == company_id)
        ).delete(synchronize_session=False)

        # ─── 2. Удаляем партнёрства ───
        db.query(Partnership).filter(
            (Partnership.requester_company_id == company_id) |
            (Partnership.target_company_id == company_id)
        ).delete(synchronize_session=False)

        # ─── 3. Удаляем уведомления сотрудников ───
        member_user_ids = [
            m.user_id for m in db.query(CompanyMember).filter(
                CompanyMember.company_id == company_id
            ).all()
        ]
        if member_user_ids:
            db.query(Notification).filter(
                Notification.user_id.in_(member_user_ids)
            ).delete(synchronize_session=False)

        # ─── 4. Удаляем данные сертификатов ───
        cert_ids = [
            c.id for c in db.query(Certificate).filter(
                (Certificate.declarant_company_id == company_id) |
                (Certificate.certifier_company_id == company_id)
            ).all()
        ]
        if cert_ids:
            db.query(CertificateAction).filter(
                CertificateAction.certificate_id.in_(cert_ids)
            ).delete(synchronize_session=False)
            db.query(CertificateDeclaration).filter(
                CertificateDeclaration.certificate_id.in_(cert_ids)
            ).delete(synchronize_session=False)
            db.query(CertificateAttachment).filter(
                CertificateAttachment.certificate_id.in_(cert_ids)
            ).delete(synchronize_session=False)
            db.query(CertificateFile).filter(
                CertificateFile.certificate_id.in_(cert_ids)
            ).delete(synchronize_session=False)
            db.query(Certificate).filter(
                Certificate.id.in_(cert_ids)
            ).delete(synchronize_session=False)

        # ─── 5. Удаляем задачи ───
        task_ids = [
            t.id for t in db.query(Task).filter(
                (Task.creator_company_id == company_id) |
                (Task.target_company_id == company_id)
            ).all()
        ]
        if task_ids:
            db.query(TaskHistory).filter(
                TaskHistory.task_id.in_(task_ids)
            ).delete(synchronize_session=False)
            db.query(TaskAttachment).filter(
                TaskAttachment.task_id.in_(task_ids)
            ).delete(synchronize_session=False)
            db.query(Task).filter(
                Task.id.in_(task_ids)
            ).delete(synchronize_session=False)

        # ─── 6. Удаляем декларации ───
        decl_ids = [
            d.id for d in db.query(Declaration).filter(
                Declaration.company_id == company_id
            ).all()
        ]
        if decl_ids:
            db.query(DeclarationAttachment).filter(
                DeclarationAttachment.declaration_id.in_(decl_ids)
            ).delete(synchronize_session=False)
            db.query(DeclarationVehicle).filter(
                DeclarationVehicle.declaration_id.in_(decl_ids)
            ).delete(synchronize_session=False)
            db.query(Declaration).filter(
                Declaration.id.in_(decl_ids)
            ).delete(synchronize_session=False)

        # ─── 7. Удаляем группы деклараций ───
        db.query(DeclarationGroup).filter(
            DeclarationGroup.company_id == company_id
        ).delete(synchronize_session=False)

        # ─── 8. Удаляем документы и папки ───
        db.query(FolderAccess).filter(
            FolderAccess.folder_id.in_(
                db.query(Folder.id).filter(Folder.company_id == company_id)
            )
        ).delete(synchronize_session=False)
        db.query(Document).filter(
            Document.company_id == company_id
        ).delete(synchronize_session=False)
        db.query(Folder).filter(
            Folder.company_id == company_id
        ).delete(synchronize_session=False)

        # ─── 9. Удаляем клиентов ───
        client_ids = [
            c.id for c in db.query(Client).filter(
                Client.company_id == company_id
            ).all()
        ]
        if client_ids:
            db.query(ClientAccess).filter(
                ClientAccess.client_id.in_(client_ids)
            ).delete(synchronize_session=False)
            db.query(Client).filter(
                Client.id.in_(client_ids)
            ).delete(synchronize_session=False)

        # ─── 10. Удаляем членство ───
        db.query(CompanyMember).filter(
            CompanyMember.company_id == company_id
        ).delete(synchronize_session=False)

        # ─── 11. Удаляем фирму ───
        db.query(Company).filter(
            Company.id == company_id
        ).delete(synchronize_session=False)

        db.commit()
        return {"message": f"Фирма {company_name} и все связанные данные удалены"}

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=500,
            detail=f"Ошибка при удалении: {str(e)}"
        )


@router.post("/companies/{company_id}/message")
async def send_message_to_company(
    company_id: int,
    data: AdminMessageRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Отправить сообщение директору фирмы.
    Сообщение приходит в Telegram и в уведомления CRM.
    """
    company = db.query(Company).filter(Company.id == company_id).first()
    if not company:
        raise HTTPException(status_code=404, detail="Фирма не найдена")

    director_member = db.query(CompanyMember).filter(
        CompanyMember.company_id == company_id,
        CompanyMember.role == "director",
        CompanyMember.is_active == True
    ).first()

    if not director_member:
        raise HTTPException(status_code=404, detail="Директор фирмы не назначен")

    director = db.query(User).filter(
        User.id == director_member.user_id
    ).first()

    # Уведомление в CRM
    notif_service = NotificationService(db)
    notif_service.create(
        user_id=director.id,
        type="admin_message",
        title="Сообщение от администратора",
        message=data.message
    )
    db.commit()

    # Уведомление в Telegram
    if director.telegram_chat_id:
        await telegram_service.send_admin_message_to_user(
            director.telegram_chat_id,
            data.message
        )

    return {"message": "Сообщение отправлено директору фирмы"}

# ═══════════════════════════════════════════
# ПОЛЬЗОВАТЕЛИ
# ═══════════════════════════════════════════

@router.get("/users", response_model=List[UserAdminView])
def list_users(
    search: Optional[str] = None,
    activity_type: Optional[str] = None,
    company_id: Optional[int] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Список всех пользователей"""
    query = db.query(User).filter(User.is_admin == False)

    if search:
        query = query.filter(
            User.full_name.ilike(f"%{search}%") |
            User.email.ilike(f"%{search}%") |
            User.phone.ilike(f"%{search}%")
        )
    if activity_type:
        query = query.filter(User.activity_type == activity_type)

    users = query.order_by(User.created_at.desc()).offset(skip).limit(limit).all()

    result = []
    for user in users:
        membership = db.query(CompanyMember).filter(
            CompanyMember.user_id == user.id
        ).first()

        company_name = None
        role = None
        is_blocked = False
        comp_id = None

        if membership:
            company = db.query(Company).filter(
                Company.id == membership.company_id
            ).first()
            company_name = company.name if company else None
            comp_id = membership.company_id
            role = membership.role
            is_blocked = membership.is_blocked

        # Фильтр по company_id
        if company_id and comp_id != company_id:
            continue

        result.append(UserAdminView(
            id=user.id,
            full_name=user.full_name,
            email=user.email,
            phone=user.phone,
            activity_type=user.activity_type,
            avatar_url=user.avatar_url,
            is_active=user.is_active,
            created_at=user.created_at,
            company_id=comp_id,
            company_name=company_name,
            role=role,
            is_blocked=is_blocked,
            telegram_chat_id=user.telegram_chat_id
        ))

    return result


@router.get("/users/{user_id}")
def get_user_detail(
    user_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Детальная информация о пользователе"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    membership = db.query(CompanyMember).filter(
        CompanyMember.user_id == user.id
    ).first()

    company_data = None
    if membership:
        company = db.query(Company).filter(
            Company.id == membership.company_id
        ).first()
        if company:
            company_data = {
                "id": company.id,
                "name": company.name,
                "inn": company.inn,
                "role": membership.role,
                "is_active_in_company": membership.is_active,
                "is_blocked_in_company": membership.is_blocked
            }

    return {
        "user": {
            "id": user.id,
            "full_name": user.full_name,
            "email": user.email,
            "phone": user.phone,
            "activity_type": user.activity_type,
            "avatar_url": user.avatar_url,
            "is_active": user.is_active,
            "created_at": user.created_at.isoformat(),
            "telegram_chat_id": user.telegram_chat_id
        },
        "company": company_data
    }


@router.post("/users/{user_id}/block")
async def block_user(
    user_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Заблокировать пользователя"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    user.is_active = False

    membership = db.query(CompanyMember).filter(
        CompanyMember.user_id == user_id
    ).first()
    if membership:
        membership.is_blocked = True

    db.commit()

    if user.telegram_chat_id:
        await telegram_service.send_block_notification(
            user.telegram_chat_id,
            reason="Ваш аккаунт заблокирован администратором CRM"
        )

    return {"message": f"Пользователь {user.full_name} заблокирован"}


@router.post("/users/{user_id}/unblock")
def unblock_user(
    user_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Разблокировать пользователя"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    user.is_active = True

    membership = db.query(CompanyMember).filter(
        CompanyMember.user_id == user_id
    ).first()
    if membership:
        membership.is_blocked = False

    db.commit()
    return {"message": f"Пользователь {user.full_name} разблокирован"}


@router.delete("/users/{user_id}")
def delete_user(
    user_id: int,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Удалить пользователя"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    db.delete(user)
    db.commit()
    return {"message": f"Пользователь удалён"}


@router.post("/users/{user_id}/message")
async def send_message_to_user(
    user_id: int,
    data: AdminMessageRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Отправить сообщение пользователю в CRM и Telegram"""
    user = db.query(User).filter(User.id == user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    notif_service = NotificationService(db)
    notif_service.create(
        user_id=user.id,
        type="admin_message",
        title="Сообщение от администратора",
        message=data.message
    )
    db.commit()

    if user.telegram_chat_id:
        await telegram_service.send_admin_message_to_user(
            user.telegram_chat_id,
            data.message
        )

    return {"message": "Сообщение отправлено"}


@router.post("/users/{user_id}/assign-role")
def assign_role(
    user_id: int,
    data: AssignRoleRequest,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Назначить роль пользователю: director, senior, employee.

    При назначении директора:
    - Если у фирмы уже есть директор, старый становится senior
    - Все будущие запросы фирмы будут идти новому директору
    """
    user = db.query(User).filter(User.id == data.user_id).first()
    if not user:
        raise HTTPException(status_code=404, detail="Пользователь не найден")

    membership = db.query(CompanyMember).filter(
        CompanyMember.user_id == data.user_id,
    ).first()

    if not membership:
        raise HTTPException(
            status_code=400,
            detail="Пользователь не состоит ни в одной фирме"
        )

    # Если назначаем директором — снять старого директора
    if data.role == "director":
        old_director = db.query(CompanyMember).filter(
            CompanyMember.company_id == membership.company_id,
            CompanyMember.role == "director",
            CompanyMember.user_id != data.user_id
        ).first()
        if old_director:
            old_director.role = "senior"

    membership.role = data.role
    db.commit()

    # Уведомление
    notif_service = NotificationService(db)
    role_names = {
        "director": "Директор",
        "senior": "Старший сотрудник",
        "employee": "Сотрудник"
    }
    notif_service.create(
        user_id=data.user_id,
        type="general",
        title="Роль изменена",
        message=f"Вам назначена роль: {role_names.get(data.role, data.role)}"
    )
    db.commit()

    return {
        "message": f"Роль '{data.role}' назначена пользователю {user.full_name}"
    }


# ═══════════════════════════════════════════
# ЗАПРОСЫ
# ═══════════════════════════════════════════

@router.get("/requests", response_model=List[RequestResponse])
def list_requests(
    type: Optional[str] = None,
    request_status: Optional[str] = Query(None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """Список всех запросов для админа"""
    query = db.query(Request)

    if type:
        query = query.filter(Request.type == type)
    if request_status:
        query = query.filter(Request.status == request_status)

    requests = query.order_by(Request.created_at.desc()).offset(skip).limit(limit).all()

    result = []
    for r in requests:
        from_user = db.query(User).filter(User.id == r.from_user_id).first()
        from_company = None
        if r.from_company_id:
            from_company = db.query(Company).filter(
                Company.id == r.from_company_id
            ).first()

        to_user = None
        if r.to_user_id:
            to_user = db.query(User).filter(User.id == r.to_user_id).first()

        to_company = None
        if r.to_company_id:
            to_company = db.query(Company).filter(
                Company.id == r.to_company_id
            ).first()

        result.append(RequestResponse(
            id=r.id,
            type=r.type,
            status=r.status,
            from_user_id=r.from_user_id,
            from_user_name=from_user.full_name if from_user else None,
            from_company_id=r.from_company_id,
            from_company_name=from_company.name if from_company else None,
            to_user_id=r.to_user_id,
            to_user_name=to_user.full_name if to_user else None,
            to_company_id=r.to_company_id,
            to_company_name=to_company.name if to_company else None,
            data=r.data,
            note=r.note,
            created_at=r.created_at,
            updated_at=r.updated_at
        ))

    return result


@router.post("/requests/{request_id}/action")
def handle_request(
    request_id: int,
    data: RequestAction,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Обработать запрос: одобрить или отклонить.

    Типы обрабатываемых запросов:
    - company_registration: активировать фирму и пользователя
    - user_join: активировать пользователя в фирме
    - partnership: одобрить сотрудничество
    - message: прочитать сообщение
    """
    request_obj = db.query(Request).filter(Request.id == request_id).first()
    if not request_obj:
        raise HTTPException(status_code=404, detail="Запрос не найден")

    if request_obj.status != "pending":
        raise HTTPException(
            status_code=400,
            detail="Запрос уже обработан"
        )

    notif_service = NotificationService(db)

    if data.action == "approve":
        request_obj.status = "approved"

        if request_obj.type == "company_registration":
            # Активировать фирму
            if request_obj.from_company_id:
                company = db.query(Company).filter(
                    Company.id == request_obj.from_company_id
                ).first()
                if company:
                    company.is_active = True

                # Активировать первого пользователя и назначить директором
                member = db.query(CompanyMember).filter(
                    CompanyMember.user_id == request_obj.from_user_id,
                    CompanyMember.company_id == request_obj.from_company_id
                ).first()
                if member:
                    member.is_active = True
                    member.role = "director"

            # Уведомление пользователю
            notif_service.create(
                user_id=request_obj.from_user_id,
                type="request",
                title="Фирма зарегистрирована",
                message="Ваша фирма одобрена администратором. Добро пожаловать!"
            )

        elif request_obj.type == "user_join":
            # Активировать пользователя в фирме
            member = db.query(CompanyMember).filter(
                CompanyMember.user_id == request_obj.from_user_id,
                CompanyMember.company_id == request_obj.to_company_id
            ).first()
            if member:
                member.is_active = True

            notif_service.create(
                user_id=request_obj.from_user_id,
                type="request",
                title="Запрос одобрен",
                message="Ваш запрос на вступление в фирму одобрен"
            )

    elif data.action == "reject":
        request_obj.status = "rejected"
        request_obj.note = data.note or request_obj.note

        if request_obj.type == "company_registration":
            # Удалить неактивную фирму и членство
            if request_obj.from_company_id:
                member = db.query(CompanyMember).filter(
                    CompanyMember.user_id == request_obj.from_user_id,
                    CompanyMember.company_id == request_obj.from_company_id
                ).first()
                if member:
                    db.delete(member)

                company = db.query(Company).filter(
                    Company.id == request_obj.from_company_id
                ).first()
                if company and not company.is_active:
                    db.delete(company)

        elif request_obj.type == "user_join":
            # Удалить неактивное членство
            member = db.query(CompanyMember).filter(
                CompanyMember.user_id == request_obj.from_user_id,
                CompanyMember.company_id == request_obj.to_company_id,
                CompanyMember.is_active == False
            ).first()
            if member:
                db.delete(member)

        notif_service.create(
            user_id=request_obj.from_user_id,
            type="request",
            title="Запрос отклонён",
            message=data.note or "Ваш запрос был отклонён"
        )

    db.commit()
    return {"message": f"Запрос {data.action}"}

'''
@router.post("/recreate-tables")
def recreate_tables(
    secret: str,
    admin: User = Depends(require_admin),
    db: Session = Depends(get_db)
):
    """
    Пересоздать все таблицы.
    ⚠️ УДАЛИТ ВСЕ ДАННЫЕ! Использовать только при начальной настройке.
    """
    from app.config import settings
    if secret != settings.SECRET_KEY:
        raise HTTPException(status_code=403, detail="Неверный ключ")

    from app.database import engine, Base
    from app.models import (
        User, AdminCode, Company, CompanyMember,
        Declaration, DeclarationVehicle, DeclarationAttachment,
        DeclarationGroup, Certificate, CertificateFile,
        CertificateAttachment, CertificateAction,
        CertificateDeclaration, Task, TaskAttachment,
        TaskHistory, Document, Folder, FolderAccess,
        Client, ClientAccess, Partnership, Request, Notification
    )

    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    return {"message": "✅ Все таблицы пересозданы. Создайте админа заново через /api/auth/init-admin"}
'''