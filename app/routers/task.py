"""
Роутер задач.

Создание, обновление, удаление, история, вложения.
Для декларантов и сертификатчиков.
"""

from fastapi import APIRouter, Depends, HTTPException, status, Query
from sqlalchemy.orm import Session, joinedload
from typing import List, Optional, Tuple
from datetime import date, datetime

from app.database import get_db
from app.dependencies.auth import get_current_company_member
from app.models.user import User
from app.models.company import Company, CompanyMember
from app.models.task import Task, TaskAttachment, TaskHistory
from app.models.declaration import Declaration
from app.models.certificate import Certificate
from app.models.document import Document, Folder
from app.models.partnership import Partnership
from app.schemas.task import (
    TaskCreate, TaskUpdate, TaskResponse, TaskShort,
    TaskHistoryResponse, TaskAttachmentResponse, TaskSearch
)
from app.services.notification_service import NotificationService

router = APIRouter()


def task_to_response(t: Task, db: Session) -> TaskResponse:
    """Конвертация Task в ответ API"""
    today = date.today()

    target_company = db.query(Company).filter(
        Company.id == t.target_company_id
    ).first()
    target_user = db.query(User).filter(User.id == t.target_user_id).first()
    creator_company = db.query(Company).filter(
        Company.id == t.creator_company_id
    ).first()
    creator_user = db.query(User).filter(User.id == t.creator_user_id).first()

    attachments = []
    for a in t.attachments:
        att = TaskAttachmentResponse(
            id=a.id,
            document_id=a.document_id,
            folder_id=a.folder_id,
            declaration_id=a.declaration_id,
            certificate_id=a.certificate_id
        )
        if a.document:
            att.document_name = a.document.original_filename
        if a.folder:
            att.folder_name = a.folder.name
        if a.declaration:
            att.declaration_number = a.declaration.display_number
        if a.certificate:
            att.certificate_type = a.certificate.certificate_type
        attachments.append(att)

    history = []
    for h in t.history:
        h_user = db.query(User).filter(User.id == h.user_id).first()
        history.append(TaskHistoryResponse(
            id=h.id,
            field=h.field,
            old_value=h.old_value,
            new_value=h.new_value,
            user_id=h.user_id,
            user_name=h_user.full_name if h_user else None,
            created_at=h.created_at
        ))

    is_overdue = (
        t.deadline < today and
        t.status not in ("completed", "cancelled")
    )

    return TaskResponse(
        id=t.id,
        target_company_id=t.target_company_id,
        target_company_name=target_company.name if target_company else None,
        target_user_id=t.target_user_id,
        target_user_name=target_user.full_name if target_user else None,
        title=t.title,
        note=t.note,
        priority=t.priority,
        status=t.status,
        deadline=t.deadline,
        is_overdue=is_overdue,
        creator_company_id=t.creator_company_id,
        creator_company_name=creator_company.name if creator_company else None,
        creator_user_id=t.creator_user_id,
        creator_user_name=creator_user.full_name if creator_user else None,
        attachments=attachments,
        history=history,
        created_at=t.created_at,
        updated_at=t.updated_at
    )


@router.post("/", response_model=TaskResponse)
def create_task(
    body: TaskCreate,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Создать задачу"""
    current_user, membership, company = data

    # Проверка целевой фирмы
    if body.target_company_id != company.id:
        partnership = db.query(Partnership).filter(
            Partnership.status == "approved",
            (
                (Partnership.requester_company_id == company.id) &
                (Partnership.target_company_id == body.target_company_id)
            ) | (
                (Partnership.requester_company_id == body.target_company_id) &
                (Partnership.target_company_id == company.id)
            )
        ).first()
        if not partnership:
            raise HTTPException(
                status_code=400,
                detail="Нет партнёрства с этой фирмой"
            )

    # Проверка целевого сотрудника
    target_member = db.query(CompanyMember).filter(
        CompanyMember.user_id == body.target_user_id,
        CompanyMember.company_id == body.target_company_id,
        CompanyMember.is_active == True
    ).first()
    if not target_member:
        raise HTTPException(status_code=404, detail="Сотрудник не найден")

    task = Task(
        target_company_id=body.target_company_id,
        target_user_id=body.target_user_id,
        title=body.title,
        note=body.note,
        priority=body.priority,
        status=body.status,
        deadline=body.deadline,
        creator_company_id=company.id,
        creator_user_id=current_user.id
    )
    db.add(task)
    db.flush()

    # Вложения
    for doc_id in (body.attachment_document_ids or []):
        db.add(TaskAttachment(task_id=task.id, document_id=doc_id))
    for fid in (body.attachment_folder_ids or []):
        db.add(TaskAttachment(task_id=task.id, folder_id=fid))
    for did in (body.attachment_declaration_ids or []):
        db.add(TaskAttachment(task_id=task.id, declaration_id=did))
    for cid in (body.attachment_certificate_ids or []):
        db.add(TaskAttachment(task_id=task.id, certificate_id=cid))

    # История
    history = TaskHistory(
        task_id=task.id,
        field="status",
        new_value=body.status,
        user_id=current_user.id
    )
    db.add(history)
    db.commit()
    db.refresh(task)

    # Уведомление
    if body.target_user_id != current_user.id:
        notif_service = NotificationService(db)
        notif_service.create(
            user_id=body.target_user_id,
            type="task_assigned",
            title="Новая задача",
            message=f"Задача: {body.title}\nПриоритет: {body.priority}",
            data={"task_id": task.id}
        )
        db.commit()

    return task_to_response(task, db)


@router.get("/", response_model=List[TaskShort])
def list_tasks(
    user_filter: Optional[int] = Query(None, alias="user_id"),
    priority: Optional[str] = None,
    task_status: Optional[str] = Query(None, alias="status"),
    date_from: Optional[date] = None,
    date_to: Optional[date] = None,
    target_company_id: Optional[int] = None,
    my_only: bool = False,
    skip: int = Query(0, ge=0),
    limit: int = Query(50, ge=1, le=200),
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """
    Список задач.

    Директор видит все задачи фирмы.
    Сотрудник видит только свои.
    """
    current_user, membership, company = data

    query = db.query(Task).filter(
        (Task.creator_company_id == company.id) |
        (Task.target_company_id == company.id)
    )

    # Сотрудник видит только свои
    if membership.role == "employee":
        query = query.filter(
            (Task.creator_user_id == current_user.id) |
            (Task.target_user_id == current_user.id)
        )

    if my_only:
        query = query.filter(
            (Task.creator_user_id == current_user.id) |
            (Task.target_user_id == current_user.id)
        )
    if user_filter and membership.role in ("director", "senior"):
        query = query.filter(
            (Task.creator_user_id == user_filter) |
            (Task.target_user_id == user_filter)
        )
    if priority:
        query = query.filter(Task.priority == priority)
    if task_status:
        query = query.filter(Task.status == task_status)
    if date_from:
        query = query.filter(Task.created_at >= date_from)
    if date_to:
        query = query.filter(Task.created_at <= date_to)
    if target_company_id:
        query = query.filter(Task.target_company_id == target_company_id)

    tasks = query.order_by(Task.created_at.desc()).offset(skip).limit(limit).all()
    today = date.today()

    return [
        TaskShort(
            id=t.id,
            title=t.title,
            priority=t.priority,
            status=t.status,
            deadline=t.deadline,
            is_overdue=(
                t.deadline < today and
                t.status not in ("completed", "cancelled")
            ),
            target_user_name=(
                db.query(User).filter(User.id == t.target_user_id)
                .first().full_name if t.target_user_id else None
            ),
            creator_user_name=(
                db.query(User).filter(User.id == t.creator_user_id)
                .first().full_name if t.creator_user_id else None
            ),
            created_at=t.created_at
        )
        for t in tasks
    ]


@router.get("/{task_id}", response_model=TaskResponse)
def get_task(
    task_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Получить полные данные задачи"""
    current_user, membership, company = data

    task = db.query(Task).options(
        joinedload(Task.attachments),
        joinedload(Task.history)
    ).filter(Task.id == task_id).first()

    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")

    # Проверка доступа
    if membership.role == "employee":
        if (task.creator_user_id != current_user.id and
                task.target_user_id != current_user.id):
            raise HTTPException(status_code=403, detail="Нет доступа")

    return task_to_response(task, db)


@router.put("/{task_id}", response_model=TaskResponse)
def update_task(
    task_id: int,
    body: TaskUpdate,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Обновить задачу"""
    current_user, membership, company = data

    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")

    # Отслеживание изменений
    tracked_fields = ["status", "priority"]
    for field in tracked_fields:
        new_val = getattr(body, field, None)
        if new_val is not None and new_val != getattr(task, field):
            history = TaskHistory(
                task_id=task.id,
                field=field,
                old_value=getattr(task, field),
                new_value=new_val,
                user_id=current_user.id
            )
            db.add(history)

    # Обновление полей
    update_fields = ["title", "note", "priority", "status", "deadline"]
    for field in update_fields:
        val = getattr(body, field, None)
        if val is not None:
            setattr(task, field, val)

    # Обновление вложений
    if any([body.attachment_document_ids is not None,
            body.attachment_folder_ids is not None,
            body.attachment_declaration_ids is not None,
            body.attachment_certificate_ids is not None]):
        db.query(TaskAttachment).filter(
            TaskAttachment.task_id == task.id
        ).delete()
        for doc_id in (body.attachment_document_ids or []):
            db.add(TaskAttachment(task_id=task.id, document_id=doc_id))
        for fid in (body.attachment_folder_ids or []):
            db.add(TaskAttachment(task_id=task.id, folder_id=fid))
        for did in (body.attachment_declaration_ids or []):
            db.add(TaskAttachment(task_id=task.id, declaration_id=did))
        for cid in (body.attachment_certificate_ids or []):
            db.add(TaskAttachment(task_id=task.id, certificate_id=cid))

    db.commit()
    db.refresh(task)

    # Уведомление при смене статуса
    if body.status and task.target_user_id != current_user.id:
        notif_service = NotificationService(db)
        notif_service.create(
            user_id=task.target_user_id,
            type="task_status",
            title=f"Задача: статус изменён",
            message=f"Задача '{task.title}' — {body.status}",
            data={"task_id": task.id}
        )
        db.commit()

    return task_to_response(task, db)


@router.delete("/{task_id}")
def delete_task(
    task_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Удалить задачу"""
    current_user, membership, company = data

    task = db.query(Task).filter(Task.id == task_id).first()
    if not task:
        raise HTTPException(status_code=404, detail="Задача не найдена")

    if task.creator_user_id != current_user.id and membership.role not in ("director", "senior"):
        raise HTTPException(status_code=403, detail="Нет прав на удаление")

    db.delete(task)
    db.commit()
    return {"message": "Задача удалена"}