"""
Зависимости авторизации.

get_current_user — получение текущего пользователя из JWT.
require_role — проверка роли пользователя.
get_current_company — получение компании текущего пользователя.
require_admin — проверка что пользователь — администратор.
require_director — проверка что пользователь — директор.
require_director_or_senior — проверка что пользователь — директор или старший.
"""

from fastapi import Depends, HTTPException, status
from fastapi.security import HTTPBearer, HTTPAuthorizationCredentials
from sqlalchemy.orm import Session
from typing import Optional, Tuple

from app.database import get_db
from app.utils.security import decode_access_token
from app.models.user import User
from app.models.company import Company, CompanyMember


# ─── Схема Bearer-токена ───
security = HTTPBearer()


async def get_current_user(
    credentials: HTTPAuthorizationCredentials = Depends(security),
    db: Session = Depends(get_db)
) -> User:
    """
    Извлечь текущего пользователя из JWT токена.
    Используется как зависимость в каждом защищённом эндпоинте.

    Raises:
        HTTPException 401 — если токен невалиден
        HTTPException 403 — если пользователь заблокирован
    """
    token = credentials.credentials
    payload = decode_access_token(token)

    if payload is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Невалидный или истёкший токен",
            headers={"WWW-Authenticate": "Bearer"}
        )

    user_id = payload.get("sub")
    if user_id is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Невалидный токен: отсутствует идентификатор пользователя"
        )

    user = db.query(User).filter(User.id == int(user_id)).first()

    if user is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Пользователь не найден"
        )

    if not user.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Ваш аккаунт деактивирован"
        )

    return user


async def get_current_company_member(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
) -> Tuple[User, CompanyMember, Company]:
    """
    Получить текущего пользователя, его членство и фирму.
    Проверяет что пользователь состоит в активной фирме.

    Returns:
        Кортеж (User, CompanyMember, Company)

    Raises:
        HTTPException 403 — если не состоит в фирме
        HTTPException 403 — если фирма или членство заблокировано
    """
    membership = db.query(CompanyMember).filter(
        CompanyMember.user_id == current_user.id,
        CompanyMember.is_active == True
    ).first()

    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Вы не состоите ни в одной фирме или ваш доступ не подтверждён"
        )

    if membership.is_blocked:
        # Получаем директора для сообщения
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

    company = db.query(Company).filter(
        Company.id == membership.company_id
    ).first()

    if company is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Фирма не найдена"
        )

    if not company.is_active:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Фирма ещё не активирована администратором"
        )

    if company.is_blocked:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Фирма заблокирована администратором"
        )

    return current_user, membership, company


async def require_admin(
    current_user: User = Depends(get_current_user)
) -> User:
    """
    Проверить что текущий пользователь — администратор.

    Raises:
        HTTPException 403 — если не админ
    """
    if not current_user.is_admin:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Доступ только для администратора"
        )
    return current_user


async def require_director(
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member)
) -> Tuple[User, CompanyMember, Company]:
    """
    Проверить что текущий пользователь — директор фирмы.

    Raises:
        HTTPException 403 — если не директор
    """
    user, membership, company = data
    if membership.role != "director":
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Доступ только для директора фирмы"
        )
    return user, membership, company


async def require_director_or_senior(
    data: Tuple[User, CompanyMember, Company] = Depends(get_current_company_member)
) -> Tuple[User, CompanyMember, Company]:
    """
    Проверить что текущий пользователь — директор или старший.

    Raises:
        HTTPException 403 — если не директор и не старший
    """
    user, membership, company = data
    if membership.role not in ("director", "senior"):
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Доступ только для директора или старшего сотрудника"
        )
    return user, membership, company


def get_user_company_id(
    db: Session,
    user_id: int
) -> Optional[int]:
    """
    Получить ID фирмы пользователя.

    Returns:
        company_id или None
    """
    membership = db.query(CompanyMember).filter(
        CompanyMember.user_id == user_id,
        CompanyMember.is_active == True
    ).first()
    return membership.company_id if membership else None


def get_user_role(
    db: Session,
    user_id: int
) -> Optional[str]:
    """
    Получить роль пользователя в фирме.

    Returns:
        role или None
    """
    membership = db.query(CompanyMember).filter(
        CompanyMember.user_id == user_id,
        CompanyMember.is_active == True
    ).first()
    return membership.role if membership else None