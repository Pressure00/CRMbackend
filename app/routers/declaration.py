"""
Роутер деклараций.

CRUD + группировка + поиск + перенаправление.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session, joinedload
from typing import List, Optional, Tuple
from datetime import date, datetime

from app.database import get_db
from app.dependencies.auth import get_current_company_member
from app.models.user import User
from app.models.company import Company, CompanyMember
from app.models.declaration import (
    Declaration, DeclarationVehicle,
    DeclarationAttachment, DeclarationGroup
)
from app.models.document import Document, Folder
from app.models.client import Client
from app.models.certificate import CertificateDeclaration
from app.models.task import TaskAttachment
from app.schemas.declaration import (
    DeclarationCreate, DeclarationUpdate, DeclarationResponse,
    DeclarationShort, DeclarationVehicleResponse,
    DeclarationAttachmentResponse, DeclarationGroupCreate,
    DeclarationGroupResponse, DeclarationSearch,
    DeclarationRedirect, DeclarationGroupAdd
)
from app.services.notification_service import NotificationService

router = APIRouter()


def build_display_number(post: str, send_date: date, decl_num: str) -> str:
    """Формирование отображаемого номера: 26001/22.12.2025/0010722"""
    return f"{post}/{send_date.strftime('%d.%m.%Y')}/{decl_num}"


def declaration_to_response(d: Declaration, db: Session) -> DeclarationResponse:
    """Конвертация модели Declaration в ответ API"""
    client_name = None
    if d.client:
        client_name = d.client.company_name

    user_name = None
    if d.user:
        user_name = d.user.full_name

    group_name = None
    if d.group:
        group_name = d.group.name

    vehicles = [
        DeclarationVehicleResponse(
            id=v.id,
            vehicle_type=v.vehicle_type,
            vehicle_number=v.vehicle_number
        ) for v in d.vehicles
    ]

    attachments = []
    for a in d.attachments:
        doc_name = None
        folder_name = None
        if a.document:
            doc_name = a.document.original_filename
        if a.folder:
            folder_name = a.folder.name
        attachments.append(DeclarationAttachmentResponse(
            id=a.id,
            document_id=a.document_id,
            folder_id=a.folder_id,
            document_name=doc_name,
            folder_name=folder_name
        ))

    # Подсчёт связанных сертификатов и задач
    certs_count = db.query(CertificateDeclaration).filter(
        CertificateDeclaration.declaration_id == d.id
    ).count()
    tasks_count = db.query(TaskAttachment).filter(
        TaskAttachment.declaration_id == d.id
    ).count()

    return DeclarationResponse(
        id=d.id,
        post_number=d.post_number,
        send_date=d.send_date,
        declaration_number=d.declaration_number,
        display_number=d.display_number,
        client_id=d.client_id,
        client_name=client_name,
        regime=d.regime,
        note=d.note,
        company_id=d.company_id,
        user_id=d.user_id,
        user_name=user_name,
        group_id=d.group_id,
        group_name=group_name,
        vehicles=vehicles,
        attachments=attachments,
        created_at=d.created_at,
        updated_at=d.updated_at,
        certificates_count=certs_count,
        tasks_count=tasks_count
    )


# ═══════════════════════════════════════════
# СОЗДАНИЕ
# ═══════════════════════════════════════════

@router.post("/", response_model=DeclarationResponse)
def create_declaration(
    body: DeclarationCreate,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """
    Создать новую декларацию.

    Обязательные поля: номер поста, дата, номер декларации,
    клиент, режим, хотя бы одно транспортное средство.
    """
    current_user, membership, company = data

    # Проверка клиента
    client = db.query(Client).filter(
        Client.id == body.client_id,
        Client.company_id == company.id
    ).first()
    if not client:
        raise HTTPException(status_code=404, detail="Клиент не найден")

    display_number = build_display_number(
        body.post_number, body.send_date, body.declaration_number
    )

    # Создание декларации
    declaration = Declaration(
        post_number=body.post_number,
        send_date=body.send_date,
        declaration_number=body.declaration_number,
        display_number=display_number,
        client_id=body.client_id,
        regime=body.regime,
        note=body.note,
        company_id=company.id,
        user_id=current_user.id
    )
    db.add(declaration)
    db.flush()

    # Добавление транспорта
    for v in body.vehicles:
        vehicle = DeclarationVehicle(
            declaration_id=declaration.id,
            vehicle_type=v.vehicle_type,
            vehicle_number=v.vehicle_number
        )
        db.add(vehicle)

    # Прикрепление документов
    for doc_id in (body.attachment_document_ids or []):
        doc = db.query(Document).filter(
            Document.id == doc_id,
            Document.company_id == company.id
        ).first()
        if doc:
            att = DeclarationAttachment(
                declaration_id=declaration.id,
                document_id=doc_id
            )
            db.add(att)

    # Прикрепление папок
    for folder_id in (body.attachment_folder_ids or []):
        folder = db.query(Folder).filter(
            Folder.id == folder_id,
            Folder.company_id == company.id
        ).first()
        if folder:
            att = DeclarationAttachment(
                declaration_id=declaration.id,
                folder_id=folder_id
            )
            db.add(att)

    db.commit()
    db.refresh(declaration)

    return declaration_to_response(declaration, db)


# ═══════════════════════════════════════════
# ЧТЕНИЕ
# ═══════════════════════════════════════════

@router.get("/", response_model=List[DeclarationShort])
def list_declarations(
    user_filter: Optional[int] = Query(None, alias="user_id"),
    post_number: Optional[str] = None,
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    declaration_number: Optional[str] = None,
    client_id: Optional[int] = None,
    regime: Optional[str] = None,
    vehicle_number: Optional[str] = None,
    vehicle_type: Optional[str] = None,
    group_id: Optional[int] = None,
    my_only: bool = False,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """
    Список деклараций фирмы.

    Фильтры: по сотруднику, номеру поста, дате, номеру декларации,
    клиенту, режиму, транспорту, группе.
    """
    current_user, membership, company = data

    query = db.query(Declaration).filter(
        Declaration.company_id == company.id
    )

    # Мои декларации
    if my_only:
        query = query.filter(Declaration.user_id == current_user.id)

    # По сотруднику
    if user_filter:
        query = query.filter(Declaration.user_id == user_filter)

    # Поиск
    if post_number:
        query = query.filter(Declaration.post_number.ilike(f"%{post_number}%"))
    if date_from:
        query = query.filter(Declaration.send_date >= date_from)
    if date_to:
        query = query.filter(Declaration.send_date <= date_to)
    if declaration_number:
        query = query.filter(
            Declaration.declaration_number.ilike(f"%{declaration_number}%")
        )
    if client_id:
        query = query.filter(Declaration.client_id == client_id)
    if regime:
        query = query.filter(Declaration.regime == regime)
    if group_id:
        query = query.filter(Declaration.group_id == group_id)

    # Поиск по номеру/типу машины
    if vehicle_number or vehicle_type:
        query = query.join(DeclarationVehicle)
        if vehicle_number:
            query = query.filter(
                DeclarationVehicle.vehicle_number.ilike(f"%{vehicle_number}%")
            )
        if vehicle_type:
            query = query.filter(DeclarationVehicle.vehicle_type == vehicle_type)

    declarations = query.order_by(
        Declaration.created_at.desc()
    ).offset(skip).limit(limit).all()

    result = []
    for d in declarations:
        client_name = d.client.company_name if d.client else None
        user_name = d.user.full_name if d.user else None
        group_name = d.group.name if d.group else None

        result.append(DeclarationShort(
            id=d.id,
            display_number=d.display_number,
            client_name=client_name,
            regime=d.regime,
            user_name=user_name,
            group_id=d.group_id,
            group_name=group_name,
            created_at=d.created_at
        ))

    # Если поиск нашёл декларацию в группе — показать всю группу
    if (post_number or declaration_number) and result:
        group_ids = {r.group_id for r in result if r.group_id}
        if group_ids:
            group_decls = db.query(Declaration).filter(
                Declaration.group_id.in_(group_ids),
                Declaration.company_id == company.id
            ).all()
            existing_ids = {r.id for r in result}
            for d in group_decls:
                if d.id not in existing_ids:
                    result.append(DeclarationShort(
                        id=d.id,
                        display_number=d.display_number,
                        client_name=d.client.company_name if d.client else None,
                        regime=d.regime,
                        user_name=d.user.full_name if d.user else None,
                        group_id=d.group_id,
                        group_name=d.group.name if d.group else None,
                        created_at=d.created_at
                    ))

    return result


@router.get("/{declaration_id}", response_model=DeclarationResponse)
def get_declaration(
    declaration_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Получить полные данные декларации"""
    current_user, membership, company = data

    declaration = db.query(Declaration).options(
        joinedload(Declaration.vehicles),
        joinedload(Declaration.attachments),
        joinedload(Declaration.client),
        joinedload(Declaration.user),
        joinedload(Declaration.group)
    ).filter(
        Declaration.id == declaration_id,
        Declaration.company_id == company.id
    ).first()

    if not declaration:
        raise HTTPException(status_code=404, detail="Декларация не найдена")

    return declaration_to_response(declaration, db)

# ═══════════════════════════════════════════
# ОБНОВЛЕНИЕ
# ═══════════════════════════════════════════

@router.put("/{declaration_id}", response_model=DeclarationResponse)
def update_declaration(
    declaration_id: int,
    body: DeclarationUpdate,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Редактировать декларацию"""
    current_user, membership, company = data

    declaration = db.query(Declaration).filter(
        Declaration.id == declaration_id,
        Declaration.company_id == company.id
    ).first()
    if not declaration:
        raise HTTPException(status_code=404, detail="Декларация не найдена")

    # Обновление полей
    if body.post_number is not None:
        declaration.post_number = body.post_number
    if body.send_date is not None:
        declaration.send_date = body.send_date
    if body.declaration_number is not None:
        declaration.declaration_number = body.declaration_number
    if body.client_id is not None:
        client = db.query(Client).filter(
            Client.id == body.client_id,
            Client.company_id == company.id
        ).first()
        if not client:
            raise HTTPException(status_code=404, detail="Клиент не найден")
        declaration.client_id = body.client_id
    if body.regime is not None:
        declaration.regime = body.regime
    if body.note is not None:
        declaration.note = body.note

    # Пересчёт display_number
    declaration.display_number = build_display_number(
        declaration.post_number,
        declaration.send_date,
        declaration.declaration_number
    )

    # Обновление транспорта
    if body.vehicles is not None:
        db.query(DeclarationVehicle).filter(
            DeclarationVehicle.declaration_id == declaration.id
        ).delete()
        for v in body.vehicles:
            vehicle = DeclarationVehicle(
                declaration_id=declaration.id,
                vehicle_type=v.vehicle_type,
                vehicle_number=v.vehicle_number
            )
            db.add(vehicle)

    # Обновление документов
    if body.attachment_document_ids is not None or body.attachment_folder_ids is not None:
        db.query(DeclarationAttachment).filter(
            DeclarationAttachment.declaration_id == declaration.id
        ).delete()

        for doc_id in (body.attachment_document_ids or []):
            att = DeclarationAttachment(
                declaration_id=declaration.id,
                document_id=doc_id
            )
            db.add(att)
        for folder_id in (body.attachment_folder_ids or []):
            att = DeclarationAttachment(
                declaration_id=declaration.id,
                folder_id=folder_id
            )
            db.add(att)

    db.commit()
    db.refresh(declaration)
    return declaration_to_response(declaration, db)


# ═══════════════════════════════════════════
# УДАЛЕНИЕ
# ═══════════════════════════════════════════

@router.delete("/{declaration_id}")
def delete_declaration(
    declaration_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Удалить декларацию"""
    current_user, membership, company = data

    declaration = db.query(Declaration).filter(
        Declaration.id == declaration_id,
        Declaration.company_id == company.id
    ).first()
    if not declaration:
        raise HTTPException(status_code=404, detail="Декларация не найдена")

    db.delete(declaration)
    db.commit()
    return {"message": "Декларация удалена"}


# ═══════════════════════════════════════════
# ПЕРЕНАПРАВЛЕНИЕ
# ═══════════════════════════════════════════

@router.post("/{declaration_id}/redirect")
def redirect_declaration(
    declaration_id: int,
    body: DeclarationRedirect,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """
    Перенаправить декларацию другому сотруднику.
    Декларация становится декларацией этого сотрудника.
    """
    current_user, membership, company = data

    declaration = db.query(Declaration).filter(
        Declaration.id == declaration_id,
        Declaration.company_id == company.id
    ).first()
    if not declaration:
        raise HTTPException(status_code=404, detail="Декларация не найдена")

    # Проверка что целевой пользователь в фирме
    target_member = db.query(CompanyMember).filter(
        CompanyMember.user_id == body.target_user_id,
        CompanyMember.company_id == company.id,
        CompanyMember.is_active == True
    ).first()
    if not target_member:
        raise HTTPException(status_code=404, detail="Сотрудник не найден в фирме")

    old_user = declaration.user_id
    declaration.user_id = body.target_user_id
    db.commit()

    # Уведомление
    notif_service = NotificationService(db)
    notif_service.create(
        user_id=body.target_user_id,
        type="decl_redirect",
        title="Вам перенаправлена декларация",
        message=f"Декларация {declaration.display_number} перенаправлена вам",
        data={"declaration_id": declaration.id}
    )
    db.commit()

    return {"message": "Декларация перенаправлена"}


# ═══════════════════════════════════════════
# ГРУППЫ
# ═══════════════════════════════════════════

@router.post("/groups", response_model=DeclarationGroupResponse)
def create_group(
    body: DeclarationGroupCreate,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """
    Создать группу (папку) и сгруппировать декларации.
    """
    current_user, membership, company = data

    group = DeclarationGroup(
        name=body.name,
        company_id=company.id
    )
    db.add(group)
    db.flush()

    # Добавить декларации в группу
    for decl_id in body.declaration_ids:
        decl = db.query(Declaration).filter(
            Declaration.id == decl_id,
            Declaration.company_id == company.id
        ).first()
        if decl:
            decl.group_id = group.id

    db.commit()
    db.refresh(group)

    declarations = db.query(Declaration).filter(
        Declaration.group_id == group.id
    ).all()

    decl_shorts = [
        DeclarationShort(
            id=d.id,
            display_number=d.display_number,
            client_name=d.client.company_name if d.client else None,
            regime=d.regime,
            user_name=d.user.full_name if d.user else None,
            group_id=d.group_id,
            group_name=group.name,
            created_at=d.created_at
        ) for d in declarations
    ]

    return DeclarationGroupResponse(
        id=group.id,
        name=group.name,
        declarations=decl_shorts,
        created_at=group.created_at
    )


@router.post("/{declaration_id}/add-to-group")
def add_to_group(
    declaration_id: int,
    body: DeclarationGroupAdd,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Добавить декларацию в существующую группу"""
    current_user, membership, company = data

    declaration = db.query(Declaration).filter(
        Declaration.id == declaration_id,
        Declaration.company_id == company.id
    ).first()
    if not declaration:
        raise HTTPException(status_code=404, detail="Декларация не найдена")

    group = db.query(DeclarationGroup).filter(
        DeclarationGroup.id == body.group_id,
        DeclarationGroup.company_id == company.id
    ).first()
    if not group:
        raise HTTPException(status_code=404, detail="Группа не найдена")

    declaration.group_id = group.id
    db.commit()
    return {"message": f"Декларация добавлена в группу '{group.name}'"}


@router.post("/{declaration_id}/remove-from-group")
def remove_from_group(
    declaration_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Убрать декларацию из группы"""
    current_user, membership, company = data

    declaration = db.query(Declaration).filter(
        Declaration.id == declaration_id,
        Declaration.company_id == company.id
    ).first()
    if not declaration:
        raise HTTPException(status_code=404, detail="Декларация не найдена")

    declaration.group_id = None
    db.commit()
    return {"message": "Декларация отделена от группы"}


@router.get("/groups/list", response_model=List[DeclarationGroupResponse])
def list_groups(
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Список всех групп деклараций фирмы"""
    current_user, membership, company = data

    groups = db.query(DeclarationGroup).filter(
        DeclarationGroup.company_id == company.id
    ).all()

    result = []
    for g in groups:
        decls = db.query(Declaration).filter(
            Declaration.group_id == g.id
        ).all()
        decl_shorts = [
            DeclarationShort(
                id=d.id,
                display_number=d.display_number,
                client_name=d.client.company_name if d.client else None,
                regime=d.regime,
                user_name=d.user.full_name if d.user else None,
                group_id=d.group_id,
                group_name=g.name,
                created_at=d.created_at
            ) for d in decls
        ]
        result.append(DeclarationGroupResponse(
            id=g.id,
            name=g.name,
            declarations=decl_shorts,
            created_at=g.created_at
        ))
    return result


@router.delete("/groups/{group_id}")
def delete_group(
    group_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """
    Удалить группу. Декларации не удаляются, только разгруппировываются.
    """
    current_user, membership, company = data

    group = db.query(DeclarationGroup).filter(
        DeclarationGroup.id == group_id,
        DeclarationGroup.company_id == company.id
    ).first()
    if not group:
        raise HTTPException(status_code=404, detail="Группа не найдена")

    # Убрать декларации из группы
    db.query(Declaration).filter(
        Declaration.group_id == group_id
    ).update({"group_id": None})

    db.delete(group)
    db.commit()
    return {"message": "Группа удалена, декларации разгруппированы"}