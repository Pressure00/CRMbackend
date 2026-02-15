"""
Роутер документов и папок.

Загрузка файлов, создание папок, управление доступом,
привязка к клиентам, перемещение файлов.
"""

from fastapi import (
    APIRouter, Depends, HTTPException, status,
    Query, UploadFile, File, Form
)
from sqlalchemy.orm import Session
from typing import List, Optional, Tuple
from datetime import datetime

from app.database import get_db
from app.dependencies.auth import get_current_company_member
from app.models.user import User
from app.models.company import Company, CompanyMember
from app.models.document import Document, Folder, FolderAccess
from app.models.client import Client
from app.schemas.document import (
    FolderCreate, FolderUpdate, FolderResponse, FolderShort,
    FolderAccessResponse, DocumentResponse, DocumentShort,
    DocumentMoveRequest, DocumentClientAttach, FolderClientAttach,
    DocumentSearch
)
from app.services.file_service import file_service

router = APIRouter()


# ═══════════════════════════════════════════
# ВСПОМОГАТЕЛЬНЫЕ ФУНКЦИИ
# ═══════════════════════════════════════════

def check_folder_access(
    folder: Folder,
    user_id: int,
    db: Session
) -> bool:
    """
    Проверить доступ пользователя к папке.
    Общедоступные папки видны всем сотрудникам фирмы.
    Приватные — только создателю и тем, кому дан доступ.
    """
    if folder.access_type == "public":
        return True
    if folder.user_id == user_id:
        return True
    access = db.query(FolderAccess).filter(
        FolderAccess.folder_id == folder.id,
        FolderAccess.user_id == user_id
    ).first()
    return access is not None


def folder_to_response(f: Folder, db: Session) -> FolderResponse:
    """Конвертация Folder в ответ API"""
    creator = db.query(User).filter(User.id == f.user_id).first()
    client_name = None
    if f.client_id:
        client = db.query(Client).filter(Client.id == f.client_id).first()
        if client:
            client_name = client.company_name

    docs_count = db.query(Document).filter(
        Document.folder_id == f.id
    ).count()
    subfolders_count = db.query(Folder).filter(
        Folder.parent_folder_id == f.id
    ).count()

    access_list = []
    for acc in f.access_list:
        acc_user = db.query(User).filter(User.id == acc.user_id).first()
        access_list.append(FolderAccessResponse(
            id=acc.id,
            user_id=acc.user_id,
            user_name=acc_user.full_name if acc_user else None
        ))

    return FolderResponse(
        id=f.id,
        name=f.name,
        access_type=f.access_type,
        parent_folder_id=f.parent_folder_id,
        company_id=f.company_id,
        user_id=f.user_id,
        user_name=creator.full_name if creator else None,
        client_id=f.client_id,
        client_name=client_name,
        created_at=f.created_at,
        documents_count=docs_count,
        subfolders_count=subfolders_count,
        access_list=access_list
    )


def document_to_response(d: Document, db: Session) -> DocumentResponse:
    """Конвертация Document в ответ API"""
    user = db.query(User).filter(User.id == d.user_id).first()
    folder_name = None
    if d.folder_id:
        folder = db.query(Folder).filter(Folder.id == d.folder_id).first()
        if folder:
            folder_name = folder.name
    client_name = None
    if d.client_id:
        client = db.query(Client).filter(Client.id == d.client_id).first()
        if client:
            client_name = client.company_name

    return DocumentResponse(
        id=d.id,
        filename=d.filename,
        original_filename=d.original_filename,
        file_path=d.file_path,
        file_size=d.file_size,
        mime_type=d.mime_type,
        folder_id=d.folder_id,
        folder_name=folder_name,
        company_id=d.company_id,
        user_id=d.user_id,
        user_name=user.full_name if user else None,
        client_id=d.client_id,
        client_name=client_name,
        created_at=d.created_at
    )


# ═══════════════════════════════════════════
# ПАПКИ
# ═══════════════════════════════════════════

@router.post("/folders", response_model=FolderResponse)
def create_folder(
    body: FolderCreate,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """
    Создать папку.
    Можно указать тип доступа и список пользователей для приватной папки.
    """
    current_user, membership, company = data

    # Проверка родительской папки
    if body.parent_folder_id:
        parent = db.query(Folder).filter(
            Folder.id == body.parent_folder_id,
            Folder.company_id == company.id
        ).first()
        if not parent:
            raise HTTPException(status_code=404, detail="Родительская папка не найдена")
        if not check_folder_access(parent, current_user.id, db):
            raise HTTPException(status_code=403, detail="Нет доступа к родительской папке")

    # Проверка клиента
    if body.client_id:
        client = db.query(Client).filter(
            Client.id == body.client_id,
            Client.company_id == company.id
        ).first()
        if not client:
            raise HTTPException(status_code=404, detail="Клиент не найден")

    folder = Folder(
        name=body.name,
        access_type=body.access_type,
        parent_folder_id=body.parent_folder_id,
        company_id=company.id,
        user_id=current_user.id,
        client_id=body.client_id
    )
    db.add(folder)
    db.flush()

    # Добавление доступов для приватной папки
    if body.access_type == "private" and body.granted_user_ids:
        for uid in body.granted_user_ids:
            member = db.query(CompanyMember).filter(
                CompanyMember.user_id == uid,
                CompanyMember.company_id == company.id,
                CompanyMember.is_active == True
            ).first()
            if member:
                access = FolderAccess(
                    folder_id=folder.id,
                    user_id=uid
                )
                db.add(access)

    db.commit()
    db.refresh(folder)
    return folder_to_response(folder, db)


@router.get("/folders", response_model=List[FolderShort])
def list_folders(
    parent_folder_id: Optional[int] = None,
    client_id: Optional[int] = None,
    user_filter: Optional[int] = Query(None, alias="user_id"),
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Список папок фирмы с учётом прав доступа"""
    current_user, membership, company = data

    query = db.query(Folder).filter(Folder.company_id == company.id)

    if parent_folder_id is not None:
        query = query.filter(Folder.parent_folder_id == parent_folder_id)
    else:
        query = query.filter(Folder.parent_folder_id == None)

    if client_id:
        query = query.filter(Folder.client_id == client_id)
    if user_filter:
        query = query.filter(Folder.user_id == user_filter)

    folders = query.order_by(Folder.name).offset(skip).limit(limit).all()

    result = []
    for f in folders:
        if not check_folder_access(f, current_user.id, db):
            continue

        docs_count = db.query(Document).filter(
            Document.folder_id == f.id
        ).count()
        subfolders_count = db.query(Folder).filter(
            Folder.parent_folder_id == f.id
        ).count()
        client_name = None
        if f.client_id:
            cl = db.query(Client).filter(Client.id == f.client_id).first()
            if cl:
                client_name = cl.company_name

        result.append(FolderShort(
            id=f.id,
            name=f.name,
            access_type=f.access_type,
            documents_count=docs_count,
            subfolders_count=subfolders_count,
            client_name=client_name
        ))

    return result


@router.get("/folders/{folder_id}", response_model=FolderResponse)
def get_folder(
    folder_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Получить данные папки"""
    current_user, membership, company = data

    folder = db.query(Folder).filter(
        Folder.id == folder_id,
        Folder.company_id == company.id
    ).first()
    if not folder:
        raise HTTPException(status_code=404, detail="Папка не найдена")
    if not check_folder_access(folder, current_user.id, db):
        raise HTTPException(status_code=403, detail="Нет доступа")

    return folder_to_response(folder, db)


@router.put("/folders/{folder_id}", response_model=FolderResponse)
def update_folder(
    folder_id: int,
    body: FolderUpdate,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Обновить папку"""
    current_user, membership, company = data

    folder = db.query(Folder).filter(
        Folder.id == folder_id,
        Folder.company_id == company.id
    ).first()
    if not folder:
        raise HTTPException(status_code=404, detail="Папка не найдена")

    if folder.user_id != current_user.id and membership.role not in ("director", "senior"):
        raise HTTPException(status_code=403, detail="Нет прав на редактирование")

    if body.name is not None:
        folder.name = body.name
    if body.access_type is not None:
        folder.access_type = body.access_type
    if body.client_id is not None:
        folder.client_id = body.client_id

    # Обновление доступов
    if body.granted_user_ids is not None:
        db.query(FolderAccess).filter(
            FolderAccess.folder_id == folder.id
        ).delete()
        for uid in body.granted_user_ids:
            db.add(FolderAccess(folder_id=folder.id, user_id=uid))

    db.commit()
    db.refresh(folder)
    return folder_to_response(folder, db)


@router.delete("/folders/{folder_id}")
def delete_folder(
    folder_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Удалить папку со всем содержимым"""
    current_user, membership, company = data

    folder = db.query(Folder).filter(
        Folder.id == folder_id,
        Folder.company_id == company.id
    ).first()
    if not folder:
        raise HTTPException(status_code=404, detail="Папка не найдена")

    if folder.user_id != current_user.id and membership.role not in ("director", "senior"):
        raise HTTPException(status_code=403, detail="Нет прав")

    # Удаляем физические файлы
    docs = db.query(Document).filter(Document.folder_id == folder.id).all()
    for doc in docs:
        file_service.delete_file(doc.file_path)

    db.delete(folder)
    db.commit()
    return {"message": "Папка удалена"}


@router.post("/folders/{folder_id}/attach-client")
def attach_folder_to_client(
    folder_id: int,
    body: FolderClientAttach,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Привязать папку к клиенту"""
    current_user, membership, company = data

    folder = db.query(Folder).filter(
        Folder.id == folder_id,
        Folder.company_id == company.id
    ).first()
    if not folder:
        raise HTTPException(status_code=404, detail="Папка не найдена")

    client = db.query(Client).filter(
        Client.id == body.client_id,
        Client.company_id == company.id
    ).first()
    if not client:
        raise HTTPException(status_code=404, detail="Клиент не найден")

    folder.client_id = body.client_id
    db.commit()
    return {"message": "Папка привязана к клиенту"}


# ═══════════════════════════════════════════
# ФАЙЛЫ (ДОКУМЕНТЫ)
# ═══════════════════════════════════════════

@router.post("/upload", response_model=DocumentResponse)
async def upload_document(
    file: UploadFile = File(...),
    folder_id: Optional[int] = Form(None),
    client_id: Optional[int] = Form(None),
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Загрузить файл любого формата"""
    current_user, membership, company = data

    # Проверка папки
    if folder_id:
        folder = db.query(Folder).filter(
            Folder.id == folder_id,
            Folder.company_id == company.id
        ).first()
        if not folder:
            raise HTTPException(status_code=404, detail="Папка не найдена")
        if not check_folder_access(folder, current_user.id, db):
            raise HTTPException(status_code=403, detail="Нет доступа к папке")

    # Проверка клиента
    if client_id:
        client = db.query(Client).filter(
            Client.id == client_id,
            Client.company_id == company.id
        ).first()
        if not client:
            raise HTTPException(status_code=404, detail="Клиент не найден")

    directory = file_service.get_user_dir(company.id, current_user.id)
    saved_name, path, size, mime = await file_service.save_file(file, directory)

    doc = Document(
        filename=saved_name,
        original_filename=file.filename,
        file_path=path,
        file_size=size,
        mime_type=mime,
        folder_id=folder_id,
        company_id=company.id,
        user_id=current_user.id,
        client_id=client_id
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)

    return document_to_response(doc, db)


@router.post("/upload-multiple")
async def upload_multiple_documents(
    files: List[UploadFile] = File(...),
    folder_id: Optional[int] = Form(None),
    client_id: Optional[int] = Form(None),
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Загрузить несколько файлов"""
    current_user, membership, company = data
    directory = file_service.get_user_dir(company.id, current_user.id)

    uploaded = []
    for file in files:
        saved_name, path, size, mime = await file_service.save_file(file, directory)
        doc = Document(
            filename=saved_name,
            original_filename=file.filename,
            file_path=path,
            file_size=size,
            mime_type=mime,
            folder_id=folder_id,
            company_id=company.id,
            user_id=current_user.id,
            client_id=client_id
        )
        db.add(doc)
        uploaded.append(file.filename)

    db.commit()
    return {"message": f"Загружено {len(uploaded)} файлов", "files": uploaded}


@router.get("/files", response_model=List[DocumentShort])
def list_documents(
    folder_id: Optional[int] = None,
    client_id: Optional[int] = None,
    user_filter: Optional[int] = Query(None, alias="user_id"),
    filename: Optional[str] = None,
    skip: int = Query(0, ge=0),
    limit: int = Query(100, ge=1, le=500),
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Список файлов фирмы"""
    current_user, membership, company = data

    query = db.query(Document).filter(Document.company_id == company.id)

    if folder_id is not None:
        query = query.filter(Document.folder_id == folder_id)
    if client_id:
        query = query.filter(Document.client_id == client_id)
    if user_filter:
        query = query.filter(Document.user_id == user_filter)
    if filename:
        query = query.filter(
            Document.original_filename.ilike(f"%{filename}%")
        )

    # Фильтр по приватности папки
    docs = query.order_by(Document.created_at.desc()).offset(skip).limit(limit).all()

    result = []
    for d in docs:
        # Если файл в приватной папке — проверяем доступ
        if d.folder_id:
            folder = db.query(Folder).filter(Folder.id == d.folder_id).first()
            if folder and not check_folder_access(folder, current_user.id, db):
                continue

        user = db.query(User).filter(User.id == d.user_id).first()
        client_name = None
        if d.client_id:
            cl = db.query(Client).filter(Client.id == d.client_id).first()
            if cl:
                client_name = cl.company_name

        result.append(DocumentShort(
            id=d.id,
            original_filename=d.original_filename,
            file_size=d.file_size,
            mime_type=d.mime_type,
            user_name=user.full_name if user else None,
            client_name=client_name,
            created_at=d.created_at
        ))

    return result


@router.get("/files/{document_id}", response_model=DocumentResponse)
def get_document(
    document_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Получить данные файла"""
    current_user, membership, company = data

    doc = db.query(Document).filter(
        Document.id == document_id,
        Document.company_id == company.id
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Документ не найден")

    return document_to_response(doc, db)


@router.post("/files/{document_id}/move")
def move_document(
    document_id: int,
    body: DocumentMoveRequest,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Переместить файл в папку или из папки"""
    current_user, membership, company = data

    doc = db.query(Document).filter(
        Document.id == document_id,
        Document.company_id == company.id
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Документ не найден")

    if body.folder_id is not None:
        folder = db.query(Folder).filter(
            Folder.id == body.folder_id,
            Folder.company_id == company.id
        ).first()
        if not folder:
            raise HTTPException(status_code=404, detail="Папка не найдена")

    doc.folder_id = body.folder_id
    db.commit()
    return {"message": "Файл перемещён"}


@router.post("/files/{document_id}/attach-client")
def attach_document_to_client(
    document_id: int,
    body: DocumentClientAttach,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Привязать файл к клиенту"""
    current_user, membership, company = data

    doc = db.query(Document).filter(
        Document.id == document_id,
        Document.company_id == company.id
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Документ не найден")

    doc.client_id = body.client_id
    db.commit()
    return {"message": "Файл привязан к клиенту"}


@router.delete("/files/{document_id}")
def delete_document(
    document_id: int,
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member),
    db: Session = Depends(get_db)
):
    """Удалить файл"""
    current_user, membership, company = data

    doc = db.query(Document).filter(
        Document.id == document_id,
        Document.company_id == company.id
    ).first()
    if not doc:
        raise HTTPException(status_code=404, detail="Документ не найден")

    if doc.user_id != current_user.id and membership.role not in ("director", "senior"):
        raise HTTPException(status_code=403, detail="Нет прав")

    file_service.delete_file(doc.file_path)
    db.delete(doc)
    db.commit()
    return {"message": "Файл удалён"}