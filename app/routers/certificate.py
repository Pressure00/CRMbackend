"""
Роутер сертификатов.

Для декларантов: создание заявки, редактирование, подтверждения.
Для сертификатчиков: обработка заявки, смена статуса.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query, UploadFile, File
from sqlalchemy.orm import Session, joinedload
from typing import List, Optional, Tuple
from datetime import date, datetime

from app.database import get_db
from app.dependencies.auth import get_current_company_member
from app.models.user import User
from app.models.company import Company, CompanyMember
from app.models.certificate import (
    Certificate, CertificateFile, CertificateAttachment,
    CertificateAction, CertificateDeclaration
)
from app.models.declaration import Declaration
from app.models.document import Document, Folder
from app.models.client import Client
from app.models.partnership import Partnership
from app.schemas.certificate import (
    CertificateCreate, CertificateUpdate, CertificateResponse,
    CertificateShort, CertificateStatusUpdate,
    CertificateNumberFill, CertificateSearch,
    CertificateRedirect, CertificateAssign,
    CertificateFileResponse, CertificateActionResponse,
    CertificateDeclarationResponse, CertificateAttachmentResponse
)
from app.services.notification_service import (
    NotificationService, notify_company_director
)
from app.services.file_service import file_service

router = APIRouter()


def certificate_to_response(c: Certificate, db: Session) -> CertificateResponse:
    """Конвертация модели Certificate в ответ API"""
    client_name = c.client.company_name if c.client else None
    certifier_company_name = c.certifier_company.name if c.certifier_company else None
    declarant_company_name = c.declarant_company.name if c.declarant_company else None
    declarant_user_name = c.declarant_user.full_name if c.declarant_user else None
    assigned_user_name = c.assigned_user.full_name if c.assigned_user else None

    files = []
    for f in c.files:
        uploader = db.query(User).filter(User.id == f.uploaded_by).first()
        files.append(CertificateFileResponse(
            id=f.id,
            file_path=f.file_path,
            original_filename=f.original_filename,
            file_type=f.file_type,
            uploaded_by=f.uploaded_by,
            uploader_name=uploader.full_name if uploader else None,
            created_at=f.created_at
        ))

    attachments = []
    for a in c.attachments:
        doc_name = a.document.original_filename if a.document else None
        folder_name = a.folder.name if a.folder else None
        attachments.append(CertificateAttachmentResponse(
            id=a.id,
            document_id=a.document_id,
            folder_id=a.folder_id,
            document_name=doc_name,
            folder_name=folder_name
        ))

    declarations = []
    for link in c.declaration_links:
        decl = db.query(Declaration).filter(
            Declaration.id == link.declaration_id
        ).first()
        declarations.append(CertificateDeclarationResponse(
            id=link.id,
            declaration_id=link.declaration_id,
            display_number=decl.display_number if decl else None
        ))

    actions = []
    for act in c.actions:
        act_user = db.query(User).filter(User.id == act.user_id).first()
        actions.append(CertificateActionResponse(
            id=act.id,
            action=act.action,
            description=act.description,
            old_value=act.old_value,
            new_value=act.new_value,
            user_id=act.user_id,
            user_name=act_user.full_name if act_user else None,
            created_at=act.created_at
        ))

    return CertificateResponse(
        id=c.id,
        certifier_company_id=c.certifier_company_id,
        certifier_company_name=certifier_company_name,
        is_self=c.is_self,
        certificate_type=c.certificate_type,
        deadline=c.deadline,
        certificate_number=c.certificate_number,
        is_number_by_certifier=c.is_number_by_certifier,
        client_id=c.client_id,
        client_name=client_name,
        note=c.note,
        status=c.status,
        rejection_note=c.rejection_note,
        send_date=c.send_date,
        declarant_company_id=c.declarant_company_id,
        declarant_company_name=declarant_company_name,
        declarant_user_id=c.declarant_user_id,
        declarant_user_name=declarant_user_name,
        assigned_user_id=c.assigned_user_id,
        assigned_user_name=assigned_user_name,
        files=files,
        attachments=attachments,
        declarations=declarations,
        actions=actions,
        created_at=c.created_at,
        updated_at=c.updated_at
    )


@router.post("/", response_model=CertificateResponse)
def create_certificate(
    body: CertificateCreate,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """
    Создать заявку на сертификат (для декларантов).

    Если is_self=True — сертификат для себя.
    Если certifier_company_id указан — заявка идёт сертификатчикам.
    """
    current_user, membership, company = data

    # Проверка клиента
    client = db.query(Client).filter(
        Client.id == body.client_id,
        Client.company_id == company.id
    ).first()
    if not client:
        raise HTTPException(status_code=404, detail="Клиент не найден")

    # Проверка фирмы сертификатчика
    if not body.is_self and body.certifier_company_id:
        certifier = db.query(Company).filter(
            Company.id == body.certifier_company_id,
            Company.activity_type == "certification",
            Company.is_active == True
        ).first()
        if not certifier:
            raise HTTPException(
                status_code=404,
                detail="Фирма сертификатчиков не найдена"
            )

        # Проверка партнёрства
        partnership = db.query(Partnership).filter(
            Partnership.status == "approved",
            (
                (Partnership.requester_company_id == company.id) &
                (Partnership.target_company_id == body.certifier_company_id)
            ) | (
                (Partnership.requester_company_id == body.certifier_company_id) &
                (Partnership.target_company_id == company.id)
            )
        ).first()
        if not partnership:
            raise HTTPException(
                status_code=400,
                detail="Нет партнёрства с этой фирмой. Сначала отправьте запрос на сотрудничество."
            )

    certificate = Certificate(
        certifier_company_id=body.certifier_company_id if not body.is_self else None,
        is_self=body.is_self,
        certificate_type=body.certificate_type,
        deadline=body.deadline,
        certificate_number=body.certificate_number,
        is_number_by_certifier=body.is_number_by_certifier,
        client_id=body.client_id,
        note=body.note,
        declarant_company_id=company.id,
        declarant_user_id=current_user.id,
        status="in_progress",
        send_date=datetime.utcnow()
    )
    db.add(certificate)
    db.flush()

    # Привязка деклараций
    for decl_id in (body.declaration_ids or []):
        link = CertificateDeclaration(
            certificate_id=certificate.id,
            declaration_id=decl_id
        )
        db.add(link)

    # Прикрепление документов/папок
    for doc_id in (body.attachment_document_ids or []):
        att = CertificateAttachment(
            certificate_id=certificate.id,
            document_id=doc_id
        )
        db.add(att)
    for folder_id in (body.attachment_folder_ids or []):
        att = CertificateAttachment(
            certificate_id=certificate.id,
            folder_id=folder_id
        )
        db.add(att)

    # Лог действия
    action = CertificateAction(
        certificate_id=certificate.id,
        action="created",
        description="Заявка на сертификат создана",
        new_value="in_progress",
        user_id=current_user.id
    )
    db.add(action)

    db.commit()
    db.refresh(certificate)

    # Уведомление директору сертификатчиков
    if not body.is_self and body.certifier_company_id:
        notify_company_director(
            db, body.certifier_company_id,
            title="Новая заявка на сертификат",
            message=(
                f"От {company.name}: {body.certificate_type}\n"
                f"Срок: {body.deadline}"
            ),
            data={"certificate_id": certificate.id}
        )
        db.commit()

    return certificate_to_response(certificate, db)


@router.get("/", response_model=List[CertificateShort])
def list_certificates(
    certifier_company_id: Optional[int] = None,
    declarant_company_id: Optional[int] = None,
    certificate_number: Optional[str] = None,
    client_id: Optional[int] = None,
    cert_status: Optional[str] = Query(None, alias="status"),
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    user_filter: Optional[int] = Query(None, alias="user_id"),
    my_only: bool = False,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """
    Список сертификатов.

    Для декларантов: сертификаты, отправленные от их фирмы.
    Для сертификатчиков: сертификаты, назначенные их фирме.
    """
    current_user, membership, company = data

    if company.activity_type == "declarant":
        query = db.query(Certificate).filter(
            Certificate.declarant_company_id == company.id
        )
        if my_only:
            query = query.filter(
                Certificate.declarant_user_id == current_user.id
            )
        if user_filter:
            query = query.filter(
                Certificate.declarant_user_id == user_filter
            )
        if certifier_company_id:
            query = query.filter(
                Certificate.certifier_company_id == certifier_company_id
            )
    else:
        # Сертификатчики
        query = db.query(Certificate).filter(
            Certificate.certifier_company_id == company.id
        )
        if my_only:
            query = query.filter(
                Certificate.assigned_user_id == current_user.id
            )
        if user_filter:
            query = query.filter(
                Certificate.assigned_user_id == user_filter
            )
        if declarant_company_id:
            query = query.filter(
                Certificate.declarant_company_id == declarant_company_id
            )

    if certificate_number:
        query = query.filter(
            Certificate.certificate_number.ilike(f"%{certificate_number}%")
        )
    if client_id:
        query = query.filter(Certificate.client_id == client_id)
    if cert_status:
        query = query.filter(Certificate.status == cert_status)
    if date_from:
        query = query.filter(Certificate.send_date >= date_from)
    if date_to:
        query = query.filter(Certificate.send_date <= date_to)

    certs = query.order_by(
        Certificate.created_at.desc()
    ).offset(skip).limit(limit).all()

    result = []
    for c in certs:
        result.append(CertificateShort(
            id=c.id,
            certificate_type=c.certificate_type,
            certificate_number=c.certificate_number,
            status=c.status,
            deadline=c.deadline,
            client_name=c.client.company_name if c.client else None,
            certifier_company_name=c.certifier_company.name if c.certifier_company else None,
            declarant_company_name=c.declarant_company.name if c.declarant_company else None,
            declarant_user_name=c.declarant_user.full_name if c.declarant_user else None,
            assigned_user_name=c.assigned_user.full_name if c.assigned_user else None,
            send_date=c.send_date
        ))

    return result


@router.get("/{certificate_id}", response_model=CertificateResponse)
def get_certificate(
    certificate_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Получить полные данные сертификата"""
    current_user, membership, company = data

    cert = db.query(Certificate).options(
        joinedload(Certificate.files),
        joinedload(Certificate.attachments),
        joinedload(Certificate.declaration_links),
        joinedload(Certificate.actions),
        joinedload(Certificate.client),
        joinedload(Certificate.declarant_company),
        joinedload(Certificate.certifier_company),
        joinedload(Certificate.declarant_user),
        joinedload(Certificate.assigned_user)
    ).filter(Certificate.id == certificate_id).first()

    if not cert:
        raise HTTPException(status_code=404, detail="Сертификат не найден")

    # Проверка доступа
    if (cert.declarant_company_id != company.id and
            cert.certifier_company_id != company.id):
        raise HTTPException(status_code=403, detail="Нет доступа")

    return certificate_to_response(cert, db)

# ═══════════════════════════════════════════
# ОБНОВЛЕНИЕ (ДЕКЛАРАНТ)
# ═══════════════════════════════════════════

@router.put("/{certificate_id}", response_model=CertificateResponse)
def update_certificate(
    certificate_id: int,
    body: CertificateUpdate,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Редактировать сертификат (декларант)"""
    current_user, membership, company = data

    cert = db.query(Certificate).filter(
        Certificate.id == certificate_id,
        Certificate.declarant_company_id == company.id
    ).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Сертификат не найден")

    updatable = [
        "certificate_type", "deadline", "certificate_number",
        "is_number_by_certifier", "client_id", "note",
        "certifier_company_id", "is_self"
    ]
    for field in updatable:
        val = getattr(body, field, None)
        if val is not None:
            setattr(cert, field, val)

    # Обновление деклараций
    if body.declaration_ids is not None:
        db.query(CertificateDeclaration).filter(
            CertificateDeclaration.certificate_id == cert.id
        ).delete()
        for decl_id in body.declaration_ids:
            link = CertificateDeclaration(
                certificate_id=cert.id,
                declaration_id=decl_id
            )
            db.add(link)

    # Обновление вложений
    if body.attachment_document_ids is not None or body.attachment_folder_ids is not None:
        db.query(CertificateAttachment).filter(
            CertificateAttachment.certificate_id == cert.id
        ).delete()
        for doc_id in (body.attachment_document_ids or []):
            db.add(CertificateAttachment(
                certificate_id=cert.id, document_id=doc_id
            ))
        for fid in (body.attachment_folder_ids or []):
            db.add(CertificateAttachment(
                certificate_id=cert.id, folder_id=fid
            ))

    db.commit()
    db.refresh(cert)
    return certificate_to_response(cert, db)


@router.delete("/{certificate_id}")
def delete_certificate(
    certificate_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Удалить сертификат (декларант)"""
    current_user, membership, company = data

    cert = db.query(Certificate).filter(
        Certificate.id == certificate_id,
        Certificate.declarant_company_id == company.id
    ).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Сертификат не найден")

    db.delete(cert)
    db.commit()
    return {"message": "Сертификат удалён"}


# ═══════════════════════════════════════════
# СТАТУСЫ (СЕРТИФИКАТЧИК)
# ═══════════════════════════════════════════

@router.post("/{certificate_id}/status")
def update_status(
    certificate_id: int,
    body: CertificateStatusUpdate,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """
    Обновить статус сертификата (сертификатчик).

    Статусы: in_progress, waiting_payment, on_review,
    completed, rejected.
    """
    current_user, membership, company = data

    cert = db.query(Certificate).filter(
        Certificate.id == certificate_id,
        Certificate.certifier_company_id == company.id
    ).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Сертификат не найден")

    old_status = cert.status

    # Завершение — номер должен быть заполнен
    if body.status == "completed" and not cert.certificate_number:
        raise HTTPException(
            status_code=400,
            detail="Для завершения необходимо заполнить номер сертификата"
        )

    # Проверка наличия завершённого файла для completed
    if body.status == "completed":
        completed_file = db.query(CertificateFile).filter(
            CertificateFile.certificate_id == cert.id,
            CertificateFile.file_type == "completed"
        ).first()
        if not completed_file:
            raise HTTPException(
                status_code=400,
                detail="Для завершения необходимо прикрепить завершённый сертификат"
            )

    if body.status == "rejected":
        if not body.rejection_note:
            raise HTTPException(
                status_code=400,
                detail="При отклонении необходимо указать причину"
            )
        cert.rejection_note = body.rejection_note

    cert.status = body.status

    # Лог действия
    action = CertificateAction(
        certificate_id=cert.id,
        action="status_changed",
        description=f"Статус изменён: {old_status} → {body.status}",
        old_value=old_status,
        new_value=body.status,
        user_id=current_user.id
    )
    db.add(action)
    db.commit()

    # Уведомление декларанту
    status_names = {
        "in_progress": "В процессе",
        "waiting_payment": "Ждём оплату",
        "on_review": "На проверке",
        "completed": "Завершён",
        "rejected": "Отклонён"
    }
    notif_service = NotificationService(db)
    notif_service.create(
        user_id=cert.declarant_user_id,
        type="cert_status",
        title=f"Сертификат: {status_names.get(body.status, body.status)}",
        message=f"Статус сертификата '{cert.certificate_type}' изменён",
        data={"certificate_id": cert.id, "status": body.status}
    )
    db.commit()

    return {"message": f"Статус обновлён: {body.status}"}


@router.post("/{certificate_id}/fill-number")
def fill_certificate_number(
    certificate_id: int,
    body: CertificateNumberFill,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Заполнить номер сертификата (сертификатчик)"""
    current_user, membership, company = data

    cert = db.query(Certificate).filter(
        Certificate.id == certificate_id,
        Certificate.certifier_company_id == company.id,
        Certificate.is_number_by_certifier == True
    ).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Сертификат не найден")

    cert.certificate_number = body.certificate_number

    action = CertificateAction(
        certificate_id=cert.id,
        action="number_filled",
        description=f"Номер сертификата заполнен: {body.certificate_number}",
        new_value=body.certificate_number,
        user_id=current_user.id
    )
    db.add(action)
    db.commit()

    return {"message": "Номер сертификата заполнен"}


@router.post("/{certificate_id}/assign")
def assign_certificate(
    certificate_id: int,
    body: CertificateAssign,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Назначить сертификат сотруднику (директор сертификатчиков)"""
    current_user, membership, company = data

    if membership.role not in ("director", "senior"):
        raise HTTPException(status_code=403, detail="Только директор или старший")

    cert = db.query(Certificate).filter(
        Certificate.id == certificate_id,
        Certificate.certifier_company_id == company.id
    ).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Сертификат не найден")

    target = db.query(CompanyMember).filter(
        CompanyMember.user_id == body.assigned_user_id,
        CompanyMember.company_id == company.id,
        CompanyMember.is_active == True
    ).first()
    if not target:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")

    cert.assigned_user_id = body.assigned_user_id
    db.commit()

    notif_service = NotificationService(db)
    notif_service.create(
        user_id=body.assigned_user_id,
        type="task_assigned",
        title="Вам назначен сертификат",
        message=f"Сертификат: {cert.certificate_type}",
        data={"certificate_id": cert.id}
    )
    db.commit()

    return {"message": "Сертификат назначен сотруднику"}


@router.post("/{certificate_id}/redirect")
def redirect_certificate(
    certificate_id: int,
    body: CertificateRedirect,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Перенаправить сертификат другому сотруднику"""
    current_user, membership, company = data

    cert = db.query(Certificate).filter(
        Certificate.id == certificate_id
    ).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Сертификат не найден")

    # Проверка доступа
    if cert.declarant_company_id == company.id:
        cert.declarant_user_id = body.target_user_id
    elif cert.certifier_company_id == company.id:
        cert.assigned_user_id = body.target_user_id
    else:
        raise HTTPException(status_code=403, detail="Нет доступа")

    db.commit()

    notif_service = NotificationService(db)
    notif_service.create(
        user_id=body.target_user_id,
        type="cert_status",
        title="Вам перенаправлен сертификат",
        message=f"Сертификат: {cert.certificate_type}",
        data={"certificate_id": cert.id}
    )
    db.commit()

    return {"message": "Сертификат перенаправлен"}


# ═══════════════════════════════════════════
# ПОДТВЕРЖДЕНИЯ И ФАЙЛЫ
# ═══════════════════════════════════════════

@router.post("/{certificate_id}/confirm-review")
def confirm_review(
    certificate_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Декларант подтверждает проверку документа"""
    current_user, membership, company = data

    cert = db.query(Certificate).filter(
        Certificate.id == certificate_id,
        Certificate.declarant_company_id == company.id,
        Certificate.status == "on_review"
    ).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Сертификат не найден")

    cert.status = "review_confirmed"
    action = CertificateAction(
        certificate_id=cert.id,
        action="review_confirmed",
        description="Проверка документа подтверждена",
        old_value="on_review",
        new_value="review_confirmed",
        user_id=current_user.id
    )
    db.add(action)
    db.commit()

    return {"message": "Проверка подтверждена"}


@router.post("/{certificate_id}/confirm-payment")
def confirm_payment(
    certificate_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Сертификатчик подтверждает оплату"""
    current_user, membership, company = data

    cert = db.query(Certificate).filter(
        Certificate.id == certificate_id,
        Certificate.certifier_company_id == company.id,
        Certificate.status == "waiting_payment"
    ).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Сертификат не найден")

    cert.status = "payment_confirmed"
    action = CertificateAction(
        certificate_id=cert.id,
        action="payment_confirmed",
        description="Платёж подтверждён",
        old_value="waiting_payment",
        new_value="payment_confirmed",
        user_id=current_user.id
    )
    db.add(action)
    db.commit()

    return {"message": "Платёж подтверждён"}


@router.post("/{certificate_id}/upload-file")
async def upload_certificate_file(
    certificate_id: int,
    file_type: str = Query(..., description="general, review, payment, completed"),
    file: UploadFile = File(...),
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """
    Загрузить файл к сертификату.

    file_type: general, review (для проверки), payment (платёж),
    completed (завершённый сертификат).
    """
    current_user, membership, company = data

    cert = db.query(Certificate).filter(
        Certificate.id == certificate_id
    ).first()
    if not cert:
        raise HTTPException(status_code=404, detail="Сертификат не найден")

    # Проверка доступа
    if (cert.declarant_company_id != company.id and
            cert.certifier_company_id != company.id):
        raise HTTPException(status_code=403, detail="Нет доступа")

    directory = file_service.get_certificates_dir(company.id)
    saved_name, path, size, mime = await file_service.save_file(file, directory)

    cert_file = CertificateFile(
        certificate_id=cert.id,
        file_path=path,
        original_filename=file.filename,
        file_type=file_type,
        uploaded_by=current_user.id
    )
    db.add(cert_file)

    # Лог
    action = CertificateAction(
        certificate_id=cert.id,
        action="file_uploaded",
        description=f"Файл загружен: {file.filename} ({file_type})",
        new_value=file_type,
        user_id=current_user.id
    )
    db.add(action)
    db.commit()

    return {
        "message": "Файл загружен",
        "file_id": cert_file.id,
        "file_path": path
    }