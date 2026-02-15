"""
Роутер запросов.

Для директоров: просмотр и обработка запросов.
Для директоров/старших: отправка сообщений админу.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_
from typing import List, Optional, Tuple

from app.database import get_db
from app.dependencies.auth import (
    get_current_company_member,
    require_director, require_director_or_senior
)
from app.models.user import User
from app.models.company import Company, CompanyMember
from app.models.request import Request, Notification
from app.models.partnership import Partnership
from app.schemas.request import (
    RequestResponse, RequestAction, MessageToAdmin, RequestSearch
)
from app.services.notification_service import (
    NotificationService, notify_admin
)
from app.services.telegram_service import telegram_service

router = APIRouter()


@router.get("/", response_model=List[RequestResponse])
def list_requests(
    type: Optional[str] = None,
    req_status: Optional[str] = Query(None, alias="status"),
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=100),
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """
    Список запросов для директора фирмы.
    Показывает запросы на вступление и сотрудничество.
    """
    current_user, membership, company = data

    if membership.role not in ("director", "senior"):
        raise HTTPException(status_code=403, detail="Доступ только для директора или старшего")

    query = db.query(Request).filter(
        or_(
            Request.to_company_id == company.id,
            Request.to_user_id == current_user.id
        )
    )

    if type:
        query = query.filter(Request.type == type)
    if req_status:
        query = query.filter(Request.status == req_status)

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


@router.post("/{request_id}/action")
def handle_request(
    request_id: int,
    body: RequestAction,
    data: Tuple[User, CompanyMember, Company] = Depends(require_director),
    db: Session = Depends(get_db)
):
    """
    Обработать запрос: одобрить или отклонить.

    Типы:
    - user_join: одобрить вступление в фирму
    - partnership: одобрить сотрудничество
    """
    current_user, membership, company = data

    request_obj = db.query(Request).filter(
        Request.id == request_id,
        or_(
            Request.to_company_id == company.id,
            Request.to_user_id == current_user.id
        )
    ).first()

    if not request_obj:
        raise HTTPException(status_code=404, detail="Запрос не найден")

    if request_obj.status != "pending":
        raise HTTPException(status_code=400, detail="Запрос уже обработан")

    notif_service = NotificationService(db)

    if body.action == "approve":
        request_obj.status = "approved"

        if request_obj.type == "user_join":
            # Активировать пользователя в фирме
            member = db.query(CompanyMember).filter(
                CompanyMember.user_id == request_obj.from_user_id,
                CompanyMember.company_id == company.id
            ).first()
            if member:
                member.is_active = True

            notif_service.create(
                user_id=request_obj.from_user_id,
                type="request",
                title="Запрос одобрен",
                message=f"Вы приняты в фирму {company.name}"
            )

        elif request_obj.type == "partnership":
            # Одобрить партнёрство
            partnership = db.query(Partnership).filter(
                Partnership.requester_company_id == request_obj.from_company_id,
                Partnership.target_company_id == company.id,
                Partnership.status == "pending"
            ).first()
            if partnership:
                partnership.status = "approved"

            notif_service.create(
                user_id=request_obj.from_user_id,
                type="partnership",
                title="Сотрудничество одобрено",
                message=f"Фирма {company.name} одобрила сотрудничество"
            )

    elif body.action == "reject":
        request_obj.status = "rejected"
        request_obj.note = body.note or request_obj.note

        if request_obj.type == "user_join":
            # Удалить неактивное членство
            member = db.query(CompanyMember).filter(
                CompanyMember.user_id == request_obj.from_user_id,
                CompanyMember.company_id == company.id,
                CompanyMember.is_active == False
            ).first()
            if member:
                db.delete(member)

            notif_service.create(
                user_id=request_obj.from_user_id,
                type="request",
                title="Запрос отклонён",
                message=body.note or f"Ваш запрос на вступление в фирму {company.name} отклонён"
            )

        elif request_obj.type == "partnership":
            partnership = db.query(Partnership).filter(
                Partnership.requester_company_id == request_obj.from_company_id,
                Partnership.target_company_id == company.id,
                Partnership.status == "pending"
            ).first()
            if partnership:
                partnership.status = "rejected"

            notif_service.create(
                user_id=request_obj.from_user_id,
                type="partnership",
                title="Запрос на сотрудничество отклонён",
                message=body.note or f"Фирма {company.name} отклонила запрос"
            )

    db.commit()
    return {"message": f"Запрос {body.action}"}


@router.post("/message-to-admin")
async def send_message_to_admin(
    body: MessageToAdmin,
    data: Tuple[User, CompanyMember, Company] = Depends(require_director_or_senior),
    db: Session = Depends(get_db)
):
    """
    Отправить сообщение администратору.
    Доступно только директорам и старшим.
    """
    current_user, membership, company = data

    # Создание запроса-сообщения
    request_obj = Request(
        type="message",
        status="pending",
        from_user_id=current_user.id,
        from_company_id=company.id,
        note=body.message,
        data={
            "sender_name": current_user.full_name,
            "sender_company": company.name,
            "sender_role": membership.role
        }
    )
    db.add(request_obj)

    # Уведомление админу
    notify_admin(
        db,
        title=f"Сообщение от {current_user.full_name}",
        message=f"Фирма: {company.name}\n\n{body.message}",
        data={
            "request_type": "message",
            "from_user_id": current_user.id,
            "from_company_id": company.id
        }
    )
    db.commit()

    # Telegram
    from app.config import settings
    if settings.ADMIN_TELEGRAM_CHAT_ID:
        await telegram_service.send_message(
            settings.ADMIN_TELEGRAM_CHAT_ID,
            f"📩 <b>Сообщение от пользователя</b>\n\n"
            f"👤 {current_user.full_name}\n"
            f"🏢 {company.name}\n\n"
            f"{body.message}"
        )

    return {"message": "Сообщение отправлено администратору"}