"""
Роутер сотрудничающих компаний.

Отправка запроса, поиск по ИНН, список партнёров, удаление.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from sqlalchemy import or_, and_
from typing import List, Optional, Tuple

from app.database import get_db
from app.dependencies.auth import get_current_company_member, require_director_or_senior
from app.models.user import User
from app.models.company import Company, CompanyMember
from app.models.partnership import Partnership
from app.models.request import Request
from app.schemas.partnership import (
    PartnershipRequest, PartnershipLookup, PartnershipResponse,
    PartnerCompanyResponse
)
from app.services.notification_service import notify_company_director

router = APIRouter()


@router.post("/lookup", response_model=PartnershipLookup)
def lookup_company_for_partnership(
    body: PartnershipRequest,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Поиск фирмы по ИНН для сотрудничества"""
    current_user, membership, company = data

    target = db.query(Company).filter(
        Company.inn == body.target_inn,
        Company.is_active == True
    ).first()

    if not target:
        return PartnershipLookup(found=False)

    if target.id == company.id:
        raise HTTPException(
            status_code=400,
            detail="Нельзя отправить запрос своей фирме"
        )

    return PartnershipLookup(
        found=True,
        company_id=target.id,
        company_name=target.name,
        activity_type=target.activity_type
    )


@router.post("/request")
def send_partnership_request(
    body: PartnershipRequest,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """
    Отправить запрос на сотрудничество.
    Запрос поступает директору целевой фирмы.
    """
    current_user, membership, company = data

    target = db.query(Company).filter(
        Company.inn == body.target_inn,
        Company.is_active == True
    ).first()

    if not target:
        raise HTTPException(
            status_code=404,
            detail="Фирма с таким ИНН не найдена"
        )

    if target.id == company.id:
        raise HTTPException(status_code=400, detail="Нельзя отправить запрос своей фирме")

    # Проверка: нет ли уже партнёрства или запроса
    existing = db.query(Partnership).filter(
        or_(
            and_(
                Partnership.requester_company_id == company.id,
                Partnership.target_company_id == target.id
            ),
            and_(
                Partnership.requester_company_id == target.id,
                Partnership.target_company_id == company.id
            )
        )
    ).first()

    if existing:
        if existing.status == "approved":
            raise HTTPException(
                status_code=400,
                detail="Вы уже сотрудничаете с этой фирмой"
            )
        if existing.status == "pending":
            raise HTTPException(
                status_code=400,
                detail="Запрос на сотрудничество уже отправлен"
            )

    # Создание партнёрства
    partnership = Partnership(
        requester_company_id=company.id,
        target_company_id=target.id,
        status="pending",
        note=body.note
    )
    db.add(partnership)

    # Создание запроса
    request_obj = Request(
        type="partnership",
        status="pending",
        from_user_id=current_user.id,
        from_company_id=company.id,
        to_company_id=target.id,
        data={
            "partnership_requester": company.name,
            "partnership_requester_inn": company.inn,
            "partnership_target": target.name
        },
        note=f"Фирма {company.name} хочет сотрудничать с {target.name}"
    )
    db.add(request_obj)
    db.commit()

    # Уведомление директору целевой фирмы
    notify_company_director(
        db, target.id,
        title="Запрос на сотрудничество",
        message=f"Фирма {company.name} ({company.inn}) хочет сотрудничать с вами",
        data={
            "request_type": "partnership",
            "company_id": company.id,
            "company_name": company.name
        }
    )
    db.commit()

    return {"message": f"Запрос на сотрудничество отправлен фирме {target.name}"}


@router.get("/", response_model=List[PartnerCompanyResponse])
def list_partners(
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Список сотрудничающих компаний"""
    current_user, membership, company = data

    partnerships = db.query(Partnership).filter(
        Partnership.status == "approved",
        or_(
            Partnership.requester_company_id == company.id,
            Partnership.target_company_id == company.id
        )
    ).all()

    result = []
    for p in partnerships:
        # Определяем партнёра
        if p.requester_company_id == company.id:
            partner_id = p.target_company_id
        else:
            partner_id = p.requester_company_id

        partner = db.query(Company).filter(Company.id == partner_id).first()
        if partner:
            result.append(PartnerCompanyResponse(
                partnership_id=p.id,
                company_id=partner.id,
                company_name=partner.name,
                company_inn=partner.inn,
                activity_type=partner.activity_type,
                created_at=p.created_at
            ))

    return result


@router.get("/pending", response_model=List[PartnershipResponse])
def list_pending_partnerships(
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Список ожидающих запросов на сотрудничество"""
    current_user, membership, company = data

    partnerships = db.query(Partnership).filter(
        Partnership.status == "pending",
        or_(
            Partnership.requester_company_id == company.id,
            Partnership.target_company_id == company.id
        )
    ).all()

    result = []
    for p in partnerships:
        req_company = db.query(Company).filter(
            Company.id == p.requester_company_id
        ).first()
        tgt_company = db.query(Company).filter(
            Company.id == p.target_company_id
        ).first()

        result.append(PartnershipResponse(
            id=p.id,
            requester_company_id=p.requester_company_id,
            requester_company_name=req_company.name if req_company else None,
            requester_company_inn=req_company.inn if req_company else None,
            target_company_id=p.target_company_id,
            target_company_name=tgt_company.name if tgt_company else None,
            target_company_inn=tgt_company.inn if tgt_company else None,
            status=p.status,
            note=p.note,
            created_at=p.created_at
        ))

    return result


@router.delete("/{partnership_id}")
def delete_partnership(
    partnership_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """
    Удалить сотрудничество.
    После удаления фирма больше не будет партнёром.
    """
    current_user, membership, company = data

    partnership = db.query(Partnership).filter(
        Partnership.id == partnership_id,
        or_(
            Partnership.requester_company_id == company.id,
            Partnership.target_company_id == company.id
        )
    ).first()

    if not partnership:
        raise HTTPException(status_code=404, detail="Партнёрство не найдено")

    db.delete(partnership)
    db.commit()
    return {"message": "Сотрудничество удалено"}