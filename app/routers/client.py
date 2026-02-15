"""
Роутер клиентов (контрагентов).

CRUD + доступность + связанные данные.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session
from typing import List, Optional, Tuple
from datetime import datetime

from app.database import get_db
from app.dependencies.auth import get_current_company_member
from app.models.user import User
from app.models.company import Company, CompanyMember
from app.models.client import Client, ClientAccess
from app.models.declaration import Declaration
from app.models.certificate import Certificate
from app.models.document import Document, Folder
from app.models.task import Task, TaskAttachment
from app.schemas.client import (
    ClientCreate, ClientUpdate, ClientResponse, ClientShort,
    ClientAccessResponse, ClientDetailActivity, ClientSearch
)

router = APIRouter()


def check_client_access(client: Client, user_id: int, db: Session) -> bool:
    """Проверить доступ к приватному клиенту"""
    if client.access_type == "public":
        return True
    if client.user_id == user_id:
        return True
    access = db.query(ClientAccess).filter(
        ClientAccess.client_id == client.id,
        ClientAccess.user_id == user_id
    ).first()
    return access is not None


def client_to_response(c: Client, db: Session) -> ClientResponse:
    """Конвертация Client в ответ API"""
    user = db.query(User).filter(User.id == c.user_id).first()

    access_list = []
    for acc in c.access_list:
        acc_user = db.query(User).filter(User.id == acc.user_id).first()
        access_list.append(ClientAccessResponse(
            id=acc.id,
            user_id=acc.user_id,
            user_name=acc_user.full_name if acc_user else None
        ))

    # Подсчёт связей
    decls = db.query(Declaration).filter(
        Declaration.client_id == c.id
    ).count()
    certs = db.query(Certificate).filter(
        Certificate.client_id == c.id
    ).count()
    docs = db.query(Document).filter(
        Document.client_id == c.id
    ).count()
    folders = db.query(Folder).filter(
        Folder.client_id == c.id
    ).count()
    tasks = db.query(TaskAttachment).join(Task).filter(
        TaskAttachment.declaration_id != None
    ).count()  # Упрощённый подсчёт

    return ClientResponse(
        id=c.id,
        company_name=c.company_name,
        inn=c.inn,
        director_name=c.director_name,
        access_type=c.access_type,
        note=c.note,
        company_id=c.company_id,
        user_id=c.user_id,
        user_name=user.full_name if user else None,
        created_at=c.created_at,
        updated_at=c.updated_at,
        access_list=access_list,
        declarations_count=decls,
        certificates_count=certs,
        documents_count=docs,
        folders_count=folders,
        tasks_count=tasks
    )


@router.post("/", response_model=ClientResponse)
def create_client(
    body: ClientCreate,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Добавить клиента"""
    current_user, membership, company = data

    client = Client(
        company_name=body.company_name,
        inn=body.inn,
        director_name=body.director_name,
        access_type=body.access_type,
        note=body.note,
        company_id=company.id,
        user_id=current_user.id
    )
    db.add(client)
    db.flush()

    # Доступы для приватного клиента
    if body.access_type == "private" and body.granted_user_ids:
        for uid in body.granted_user_ids:
            member = db.query(CompanyMember).filter(
                CompanyMember.user_id == uid,
                CompanyMember.company_id == company.id,
                CompanyMember.is_active == True
            ).first()
            if member:
                db.add(ClientAccess(client_id=client.id, user_id=uid))

    db.commit()
    db.refresh(client)
    return client_to_response(client, db)


@router.get("/", response_model=List[ClientShort])
def list_clients(
    company_name: Optional[str] = None,
    inn: Optional[str] = None,
    user_filter: Optional[int] = Query(None, alias="user_id"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Список клиентов фирмы с учётом прав доступа"""
    current_user, membership, company = data

    query = db.query(Client).filter(Client.company_id == company.id)

    if company_name:
        query = query.filter(Client.company_name.ilike(f"%{company_name}%"))
    if inn:
        query = query.filter(Client.inn.ilike(f"%{inn}%"))
    if user_filter:
        query = query.filter(Client.user_id == user_filter)

    clients = query.order_by(Client.company_name).offset(skip).limit(limit).all()

    result = []
    for c in clients:
        if not check_client_access(c, current_user.id, db):
            continue
        result.append(ClientShort(
            id=c.id,
            company_name=c.company_name,
            inn=c.inn,
            director_name=c.director_name
        ))

    return result


@router.get("/{client_id}", response_model=ClientResponse)
def get_client(
    client_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Получить полные данные клиента"""
    current_user, membership, company = data

    client = db.query(Client).filter(
        Client.id == client_id,
        Client.company_id == company.id
    ).first()
    if not client:
        raise HTTPException(status_code=404, detail="Клиент не найден")
    if not check_client_access(client, current_user.id, db):
        raise HTTPException(status_code=403, detail="Нет доступа")

    return client_to_response(client, db)


@router.get("/{client_id}/activity")
def get_client_activity(
    client_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """
    Получить все действия связанные с клиентом.
    Декларации, сертификаты, документы, папки.
    """
    current_user, membership, company = data

    client = db.query(Client).filter(
        Client.id == client_id,
        Client.company_id == company.id
    ).first()
    if not client:
        raise HTTPException(status_code=404, detail="Клиент не найден")

    # Декларации
    decls = db.query(Declaration).filter(
        Declaration.client_id == client_id
    ).order_by(Declaration.created_at.desc()).limit(50).all()
    declarations = [{
        "id": d.id,
        "display_number": d.display_number,
        "regime": d.regime,
        "created_at": d.created_at.isoformat()
    } for d in decls]

    # Сертификаты
    certs = db.query(Certificate).filter(
        Certificate.client_id == client_id
    ).order_by(Certificate.created_at.desc()).limit(50).all()
    certificates = [{
        "id": c.id,
        "certificate_type": c.certificate_type,
        "status": c.status,
        "created_at": c.created_at.isoformat()
    } for c in certs]

    # Документы
    docs = db.query(Document).filter(
        Document.client_id == client_id
    ).order_by(Document.created_at.desc()).limit(50).all()
    documents = [{
        "id": d.id,
        "original_filename": d.original_filename,
        "created_at": d.created_at.isoformat()
    } for d in docs]

    # Папки
    folders = db.query(Folder).filter(
        Folder.client_id == client_id
    ).all()
    folders_data = [{
        "id": f.id,
        "name": f.name,
        "created_at": f.created_at.isoformat()
    } for f in folders]

    return {
        "declarations": declarations,
        "certificates": certificates,
        "documents": documents,
        "folders": folders_data
    }


@router.put("/{client_id}", response_model=ClientResponse)
def update_client(
    client_id: int,
    body: ClientUpdate,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Редактировать клиента"""
    current_user, membership, company = data

    client = db.query(Client).filter(
        Client.id == client_id,
        Client.company_id == company.id
    ).first()
    if not client:
        raise HTTPException(status_code=404, detail="Клиент не найден")

    fields = ["company_name", "inn", "director_name", "access_type", "note"]
    for field in fields:
        val = getattr(body, field, None)
        if val is not None:
            setattr(client, field, val)

    if body.granted_user_ids is not None:
        db.query(ClientAccess).filter(
            ClientAccess.client_id == client.id
        ).delete()
        for uid in body.granted_user_ids:
            db.add(ClientAccess(client_id=client.id, user_id=uid))

    db.commit()
    db.refresh(client)
    return client_to_response(client, db)


@router.delete("/{client_id}")
def delete_client(
    client_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Удалить клиента"""
    current_user, membership, company = data

    client = db.query(Client).filter(
        Client.id == client_id,
        Client.company_id == company.id
    ).first()
    if not client:
        raise HTTPException(status_code=404, detail="Клиент не найден")

    if client.user_id != current_user.id and membership.role not in ("director", "senior"):
        raise HTTPException(status_code=403, detail="Нет прав")

    db.delete(client)
    db.commit()
    return {"message": "Клиент удалён"}