"""
Роутер «Мои сотрудники».

Просмотр коллег, коллег партнёрских компаний,
удаление и блокировка сотрудников (для директора).
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_
from typing import List, Optional, Tuple

from app.database import get_db
from app.dependencies.auth import (
    get_current_company_member, require_director
)
from app.models.user import User
from app.models.company import Company, CompanyMember
from app.models.partnership import Partnership
from app.models.declaration import Declaration
from app.models.certificate import Certificate
from app.models.task import Task
from app.models.document import Document, Folder
from app.models.client import Client
from app.schemas.user import UserShort
from app.schemas.company import CompanyMemberResponse, TransferDataRequest
from app.services.notification_service import NotificationService
from app.services.telegram_service import telegram_service

router = APIRouter()


@router.get("/", response_model=dict)
def list_employees(
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """
    Список всех коллег и коллег сотрудничающих компаний.

    Возвращает структуру:
    {
        "my_company": { "name": ..., "members": [...] },
        "partner_companies": [
            { "name": ..., "members": [...] },
            ...
        ]
    }
    """
    current_user, membership, company = data

    if membership.role not in ("director", "senior"):
        raise HTTPException(
            status_code=403,
            detail="Доступ только для директора или старшего"
        )

    # Мои коллеги
    my_members = db.query(CompanyMember).filter(
        CompanyMember.company_id == company.id,
        CompanyMember.is_active == True
    ).all()

    my_colleagues = []
    for m in my_members:
        user = db.query(User).filter(User.id == m.user_id).first()
        if user:
            my_colleagues.append({
                "id": m.id,
                "user_id": user.id,
                "full_name": user.full_name,
                "phone": user.phone,
                "avatar_url": user.avatar_url,
                "role": m.role,
                "is_blocked": m.is_blocked,
                "activity_type": user.activity_type
            })

    # Партнёрские компании и их коллеги
    partnerships = db.query(Partnership).filter(
        Partnership.status == "approved",
        or_(
            Partnership.requester_company_id == company.id,
            Partnership.target_company_id == company.id
        )
    ).all()

    partner_companies = []
    for p in partnerships:
        partner_id = (
            p.target_company_id
            if p.requester_company_id == company.id
            else p.requester_company_id
        )
        partner = db.query(Company).filter(Company.id == partner_id).first()
        if not partner:
            continue

        partner_members = db.query(CompanyMember).filter(
            CompanyMember.company_id == partner_id,
            CompanyMember.is_active == True
        ).all()

        members_list = []
        for pm in partner_members:
            puser = db.query(User).filter(User.id == pm.user_id).first()
            if puser:
                members_list.append({
                    "user_id": puser.id,
                    "full_name": puser.full_name,
                    "phone": puser.phone,
                    "avatar_url": puser.avatar_url,
                    "role": pm.role,
                    "activity_type": puser.activity_type
                })

        partner_companies.append({
            "company_id": partner.id,
            "company_name": partner.name,
            "company_inn": partner.inn,
            "activity_type": partner.activity_type,
            "members": members_list
        })

    return {
        "my_company": {
            "company_id": company.id,
            "company_name": company.name,
            "members": my_colleagues
        },
        "partner_companies": partner_companies
    }


@router.post("/{user_id}/block")
async def block_employee(
    user_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(require_director),
    db: Session = Depends(get_db)
):
    """
    Заблокировать сотрудника.
    Автоматический выход из аккаунта.
    """
    current_user, membership, company = data

    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Нельзя заблокировать себя")

    target_member = db.query(CompanyMember).filter(
        CompanyMember.user_id == user_id,
        CompanyMember.company_id == company.id,
        CompanyMember.is_active == True
    ).first()
    if not target_member:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")

    target_member.is_blocked = True
    db.commit()

    # Уведомление через Telegram
    target_user = db.query(User).filter(User.id == user_id).first()
    if target_user and target_user.telegram_chat_id:
        await telegram_service.send_block_notification(
            target_user.telegram_chat_id,
            reason=(
                f"Вы были заблокированы директором фирмы {company.name}. "
                f"Для уточнения свяжитесь: {current_user.phone}"
            )
        )

    return {"message": "Сотрудник заблокирован"}


@router.post("/{user_id}/unblock")
def unblock_employee(
    user_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(require_director),
    db: Session = Depends(get_db)
):
    """Разблокировать сотрудника"""
    current_user, membership, company = data

    target_member = db.query(CompanyMember).filter(
        CompanyMember.user_id == user_id,
        CompanyMember.company_id == company.id
    ).first()
    if not target_member:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")

    target_member.is_blocked = False
    db.commit()

    notif_service = NotificationService(db)
    notif_service.create(
        user_id=user_id,
        type="general",
        title="Аккаунт разблокирован",
        message=f"Ваш аккаунт разблокирован директором фирмы {company.name}"
    )
    db.commit()

    return {"message": "Сотрудник разблокирован"}


@router.delete("/{user_id}")
def remove_employee(
    user_id: int,
    body: TransferDataRequest,
    data: Tuple[User, CompanyMember, Company] = Depends(require_director),
    db: Session = Depends(get_db)
):
    """
    Удалить сотрудника из фирмы.

    Все данные (декларации, сертификаты, документы, клиенты и т.д.)
    переводятся выбранному сотруднику.
    """
    current_user, membership, company = data

    if user_id == current_user.id:
        raise HTTPException(status_code=400, detail="Нельзя удалить себя")

    # Проверка удаляемого
    target_member = db.query(CompanyMember).filter(
        CompanyMember.user_id == user_id,
        CompanyMember.company_id == company.id
    ).first()
    if not target_member:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")

    # Проверка получателя данных
    receiver_member = db.query(CompanyMember).filter(
        CompanyMember.user_id == body.target_user_id,
        CompanyMember.company_id == company.id,
        CompanyMember.is_active == True
    ).first()
    if not receiver_member:
        raise HTTPException(status_code=404, detail="Получатель данных не найден")

    if body.target_user_id == user_id:
        raise HTTPException(
            status_code=400,
            detail="Нельзя перевести данные на удаляемого пользователя"
        )

    # ─── Перевод данных ───

    # Декларации
    db.query(Declaration).filter(
        Declaration.user_id == user_id,
        Declaration.company_id == company.id
    ).update({"user_id": body.target_user_id})

    # Сертификаты (как декларант)
    db.query(Certificate).filter(
        Certificate.declarant_user_id == user_id,
        Certificate.declarant_company_id == company.id
    ).update({"declarant_user_id": body.target_user_id})

    # Сертификаты (как сертификатчик)
    db.query(Certificate).filter(
        Certificate.assigned_user_id == user_id
    ).update({"assigned_user_id": body.target_user_id})

    # Задачи (как создатель)
    db.query(Task).filter(
        Task.creator_user_id == user_id,
        Task.creator_company_id == company.id
    ).update({"creator_user_id": body.target_user_id})

    # Задачи (как исполнитель)
    db.query(Task).filter(
        Task.target_user_id == user_id,
        Task.target_company_id == company.id
    ).update({"target_user_id": body.target_user_id})

    # Документы
    db.query(Document).filter(
        Document.user_id == user_id,
        Document.company_id == company.id
    ).update({"user_id": body.target_user_id})

    # Папки
    db.query(Folder).filter(
        Folder.user_id == user_id,
        Folder.company_id == company.id
    ).update({"user_id": body.target_user_id})

    # Клиенты
    db.query(Client).filter(
        Client.user_id == user_id,
        Client.company_id == company.id
    ).update({"user_id": body.target_user_id})

    # Удаление членства
    db.delete(target_member)
    db.commit()

    # Уведомление удалённому
    notif_service = NotificationService(db)
    notif_service.create(
        user_id=user_id,
        type="general",
        title="Удалён из фирмы",
        message=(
            f"Вы были удалены из фирмы {company.name}. "
            f"Для повторного вступления отправьте запрос."
        )
    )
    db.commit()

    return {
        "message": "Сотрудник удалён, данные переданы",
        "data_transferred_to": body.target_user_id
    }