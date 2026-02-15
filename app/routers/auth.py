"""
Роутер авторизации.

Эндпоинты:
- POST /register — регистрация пользователя
- POST /login — вход в аккаунт
- POST /company/create — создание фирмы
- POST /company/join — вход в существующую фирму
- POST /company/lookup — поиск фирмы по ИНН
- POST /forgot-password — запрос на сброс пароля
- POST /admin/login — вход администратора
- GET /me — текущий пользователь
"""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session
from datetime import timedelta

from app.database import get_db
from app.config import settings
from app.utils.security import (
    hash_password, verify_password, create_access_token
)
from app.models.user import User
from app.models.company import Company, CompanyMember
from app.models.request import Request
from app.schemas.auth import (
    RegisterRequest, LoginRequest, TokenResponse,
    CompanySetupCreate, CompanySetupJoin,
    CompanyLookupResponse, RegisterResponse,
    AdminLoginRequest, ForgotPasswordRequest
)
from app.schemas.user import UserResponse
from app.dependencies.auth import get_current_user, get_current_company_member
from app.services.notification_service import notify_admin, notify_company_director
from app.services.admin_code_service import AdminCodeService

router = APIRouter()


@router.post("/register", response_model=RegisterResponse)
def register(data: RegisterRequest, db: Session = Depends(get_db)):
    """
    Регистрация нового пользователя.

    После регистрации пользователь должен создать фирму
    или войти в существующую.
    """
    # Проверка уникальности email
    existing = db.query(User).filter(User.email == data.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Пользователь с такой электронной почтой уже существует"
        )

    # Создание пользователя
    user = User(
        full_name=data.full_name,
        email=data.email,
        phone=data.phone,
        activity_type=data.activity_type,
        password_hash=hash_password(data.password),
        is_active=True
    )
    db.add(user)
    db.commit()
    db.refresh(user)

    return RegisterResponse(
        message="Регистрация успешна. Создайте фирму или войдите в существующую.",
        user_id=user.id,
        needs_company_setup=True
    )


@router.post("/login", response_model=TokenResponse)
def login(data: LoginRequest, db: Session = Depends(get_db)):
    """
    Вход в аккаунт по email и паролю.

    Возвращает JWT токен для дальнейших запросов.
    """
    user = db.query(User).filter(User.email == data.email).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверная электронная почта или пароль"
        )

    if not verify_password(data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверная электронная почта или пароль"
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ваш аккаунт деактивирован"
        )

    # Проверка блокировки в фирме
    membership = db.query(CompanyMember).filter(
        CompanyMember.user_id == user.id
    ).first()

    if membership and membership.is_blocked:
        # Найти директора для контактов
        director_member = db.query(CompanyMember).filter(
            CompanyMember.company_id == membership.company_id,
            CompanyMember.role == "director",
            CompanyMember.is_active == True
        ).first()
        director_phone = ""
        if director_member:
            director = db.query(User).filter(
                User.id == director_member.user_id
            ).first()
            if director:
                director_phone = director.phone

        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=(
                "Вы были заблокированы. Чтобы войти в аккаунт, "
                "ваш аккаунт должен быть разблокирован. "
                f"Свяжитесь с директором фирмы: {director_phone}"
            )
        )

    # Проверка блокировки фирмы
    if membership:
        company = db.query(Company).filter(
            Company.id == membership.company_id
        ).first()
        if company and company.is_blocked:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Ваша фирма заблокирована администратором"
            )

    # Проверка — нужно ли создать/войти в фирму
    needs_company = membership is None

    access_token = create_access_token(
        data={"sub": str(user.id)},
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )

    return TokenResponse(
        access_token=access_token,
        user_id=user.id,
        is_admin=user.is_admin
    )


@router.post("/admin/login", response_model=TokenResponse)
def admin_login(data: AdminLoginRequest, db: Session = Depends(get_db)):
    """
    Вход для администратора.

    Требует логин, пароль и одноразовый код из Telegram.
    """
    user = db.query(User).filter(
        User.email == data.login,
        User.is_admin == True
    ).first()

    if not user:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверные данные для входа"
        )

    if not verify_password(data.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверные данные для входа"
        )

    # Проверка одноразового кода
    code_service = AdminCodeService(db)
    if not code_service.verify_code(data.code):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Неверный или истёкший код. Получите новый код в Telegram-боте."
        )

    access_token = create_access_token(
        data={"sub": str(user.id)},
        expires_delta=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    )

    return TokenResponse(
        access_token=access_token,
        user_id=user.id,
        is_admin=True
    )


@router.post("/company/lookup", response_model=CompanyLookupResponse)
def lookup_company(data: CompanySetupJoin, db: Session = Depends(get_db)):
    """
    Поиск фирмы по ИНН.

    Используется на экране создания/входа в фирму.
    При вводе ИНН название фирмы заполняется автоматически.
    """
    company = db.query(Company).filter(Company.inn == data.inn).first()

    if company:
        return CompanyLookupResponse(
            found=True,
            company_name=company.name,
            company_id=company.id
        )
    return CompanyLookupResponse(found=False)


@router.post("/company/create")
def create_company(
    data: CompanySetupCreate,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Создание новой фирмы.

    После создания отправляется запрос администратору на одобрение.
    Пользователь становится первым членом фирмы (роль назначит админ).
    """
    # Проверка: не состоит ли уже в фирме
    existing_member = db.query(CompanyMember).filter(
        CompanyMember.user_id == current_user.id
    ).first()
    if existing_member:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Вы уже состоите в фирме"
        )

    # Проверка уникальности ИНН
    existing_company = db.query(Company).filter(
        Company.inn == data.inn
    ).first()
    if existing_company:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Фирма с таким ИНН уже зарегистрирована"
        )

    # Создание фирмы (неактивная до одобрения)
    company = Company(
        name=data.name,
        inn=data.inn,
        activity_type=current_user.activity_type,
        is_active=False
    )
    db.add(company)
    db.flush()

    # Добавление пользователя как участника
    member = CompanyMember(
        user_id=current_user.id,
        company_id=company.id,
        role="employee",  # Роль назначит админ
        is_active=False   # Активируется после одобрения
    )
    db.add(member)

    # Создание запроса для админа
    request_obj = Request(
        type="company_registration",
        status="pending",
        from_user_id=current_user.id,
        from_company_id=company.id,
        data={
            "company_name": data.name,
            "company_inn": data.inn,
            "user_name": current_user.full_name,
            "activity_type": current_user.activity_type
        },
        note=(
            f"{current_user.full_name} хочет зарегистрироваться "
            f"и зарегистрировать свою фирму {data.name}"
        )
    )
    db.add(request_obj)
    db.commit()

    # Уведомление админу
    notify_admin(
        db,
        title="Новая регистрация фирмы",
        message=(
            f"{current_user.full_name} хочет зарегистрироваться "
            f"и зарегистрировать свою фирму {data.name}"
        ),
        data={
            "request_type": "company_registration",
            "company_name": data.name,
            "user_id": current_user.id
        }
    )
    db.commit()

    return {
        "message": "Запрос на регистрацию фирмы отправлен администратору",
        "company_id": company.id
    }


@router.post("/company/join")
def join_company(
    data: CompanySetupJoin,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Вход в существующую фирму по ИНН.

    Отправляет запрос директору фирмы (или админу, если директор не назначен).
    """
    # Проверка: не состоит ли уже в фирме
    existing_member = db.query(CompanyMember).filter(
        CompanyMember.user_id == current_user.id
    ).first()
    if existing_member:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Вы уже состоите в фирме"
        )

    # Поиск фирмы
    company = db.query(Company).filter(Company.inn == data.inn).first()
    if not company:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                "Фирма с таким ИНН не найдена. "
                "Проверьте правильность введённого ИНН."
            )
        )

    # Проверка типа деятельности
    if company.activity_type != current_user.activity_type:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                f"Эта фирма занимается '{company.activity_type}', "
                f"а вы выбрали '{current_user.activity_type}'"
            )
        )

    # Проверка: нет ли уже запроса
    existing_request = db.query(Request).filter(
        Request.type == "user_join",
        Request.from_user_id == current_user.id,
        Request.to_company_id == company.id,
        Request.status == "pending"
    ).first()
    if existing_request:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Вы уже отправили запрос на вступление в эту фирму"
        )

    # Добавление как неактивный участник
    member = CompanyMember(
        user_id=current_user.id,
        company_id=company.id,
        role="employee",
        is_active=False
    )
    db.add(member)

    # Определяем кому отправить запрос
    director_member = db.query(CompanyMember).filter(
        CompanyMember.company_id == company.id,
        CompanyMember.role == "director",
        CompanyMember.is_active == True
    ).first()

    to_user_id = director_member.user_id if director_member else None

    # Создание запроса
    request_obj = Request(
        type="user_join",
        status="pending",
        from_user_id=current_user.id,
        to_company_id=company.id,
        to_user_id=to_user_id,
        data={
            "user_name": current_user.full_name,
            "company_name": company.name,
            "company_id": company.id
        },
        note=(
            f"{current_user.full_name} хочет войти "
            f"в вашу фирму {company.name}"
        )
    )
    db.add(request_obj)
    db.commit()

    # Уведомление
    if director_member:
        notify_company_director(
            db, company.id,
            title="Запрос на вступление",
            message=(
                f"{current_user.full_name} хочет войти "
                f"в вашу фирму {company.name}"
            ),
            data={
                "request_type": "user_join",
                "user_id": current_user.id,
                "company_id": company.id
            }
        )
    else:
        notify_admin(
            db,
            title="Запрос на вступление в фирму",
            message=(
                f"{current_user.full_name} хочет войти "
                f"в фирму {company.name} (директор не назначен)"
            ),
            data={
                "request_type": "user_join",
                "user_id": current_user.id,
                "company_id": company.id
            }
        )
    db.commit()

    return {
        "message": "Запрос на вступление отправлен",
        "company_name": company.name,
        "company_id": company.id
    }


@router.get("/me", response_model=UserResponse)
def get_me(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Получить данные текущего пользователя.

    Включает информацию о фирме и роли.
    """
    response = UserResponse(
        id=current_user.id,
        full_name=current_user.full_name,
        email=current_user.email,
        phone=current_user.phone,
        activity_type=current_user.activity_type,
        avatar_url=current_user.avatar_url,
        sound_enabled=current_user.sound_enabled,
        is_active=current_user.is_active,
        created_at=current_user.created_at
    )

    # Добавляем данные о фирме
    membership = db.query(CompanyMember).filter(
        CompanyMember.user_id == current_user.id,
        CompanyMember.is_active == True
    ).first()

    if membership:
        company = db.query(Company).filter(
            Company.id == membership.company_id
        ).first()
        if company:
            response.company_id = company.id
            response.company_name = company.name
            response.company_inn = company.inn
            response.role = membership.role

    return response


@router.get("/me/company-status")
def get_company_status(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """
    Проверить статус привязки к фирме.

    Возвращает:
    - needs_setup: нет фирмы
    - pending: запрос отправлен, ждём одобрения
    - active: фирма активна
    - blocked: заблокирован
    """
    membership = db.query(CompanyMember).filter(
        CompanyMember.user_id == current_user.id
    ).first()

    if not membership:
        return {"status": "needs_setup", "message": "Создайте фирму или войдите в существующую"}

    if membership.is_blocked:
        return {"status": "blocked", "message": "Вы заблокированы"}

    if not membership.is_active:
        company = db.query(Company).filter(
            Company.id == membership.company_id
        ).first()
        return {
            "status": "pending",
            "message": "Ваш запрос ожидает одобрения",
            "company_name": company.name if company else None
        }

    company = db.query(Company).filter(
        Company.id == membership.company_id
    ).first()

    if company and not company.is_active:
        return {
            "status": "pending",
            "message": "Фирма ожидает активации администратором",
            "company_name": company.name
        }

    return {
        "status": "active",
        "company_id": membership.company_id,
        "company_name": company.name if company else None,
        "role": membership.role
    }


@router.post("/forgot-password")
def forgot_password(
    data: ForgotPasswordRequest,
    db: Session = Depends(get_db)
):
    """
    Запрос на сброс пароля.

    Отправляет код подтверждения в Telegram-бот.
    Если пользователь не подключил бот — сообщает об этом.
    """
    user = db.query(User).filter(User.email == data.email).first()
    if not user:
        # Не раскрываем существование email
        return {"message": "Если аккаунт существует, код отправлен в Telegram-бот"}

    if not user.telegram_chat_id:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=(
                "Telegram-бот не подключён к вашему аккаунту. "
                "Для сброса пароля необходимо сначала запустить Telegram-бот."
            )
        )

    # Генерация кода и отправка будет через telegram_service
    return {"message": "Код для сброса пароля отправлен в Telegram-бот"}

@router.post("/init-admin")
def init_admin(
    full_name: str,
    email: str,
    phone: str,
    password: str,
    telegram_chat_id: str,
    secret: str,
    db: Session = Depends(get_db)
):
    """
    Создание первого администратора.
    Работает ТОЛЬКО если в системе ещё нет ни одного админа.
    Требует секретный ключ из переменных окружения.
    """
    # ─── Защита: проверяем секретный ключ ───
    if secret != settings.SECRET_KEY:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Неверный секретный ключ"
        )

    # ─── Защита: только если админов ещё нет ───
    existing_admin = db.query(User).filter(User.is_admin == True).first()
    if existing_admin:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Администратор уже существует. Этот эндпоинт больше не доступен."
        )

    # ─── Проверка email ───
    existing_user = db.query(User).filter(User.email == email).first()
    if existing_user:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Пользователь с таким email уже существует"
        )

    # ─── Создание админа ───
    admin = User(
        full_name=full_name,
        email=email,
        phone=phone,
        activity_type="declarant",
        password_hash=hash_password(password),
        telegram_chat_id=telegram_chat_id,
        is_active=True,
        is_admin=True,
        sound_enabled=True
    )
    db.add(admin)
    db.commit()
    db.refresh(admin)

    return {
        "message": "✅ Администратор создан!",
        "admin_id": admin.id,
        "email": admin.email,
        "telegram_chat_id": admin.telegram_chat_id,
        "next_step": "Отправьте /admin_code в Telegram-бот для получения кода входа"
    }