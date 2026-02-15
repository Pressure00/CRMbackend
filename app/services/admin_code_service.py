"""
Сервис генерации кода администратора.

Код генерируется каждые 24 часа и отправляется в Telegram.
Используется для дополнительной защиты входа админа.
"""

from datetime import datetime, timedelta
from sqlalchemy.orm import Session

from app.models.user import AdminCode
from app.utils.security import generate_admin_code
from app.services.telegram_service import telegram_service


class AdminCodeService:
    """Сервис управления кодами администратора"""

    def __init__(self, db: Session):
        self.db = db

    def get_active_code(self) -> AdminCode | None:
        """
        Получить текущий активный код.

        Returns:
            Активный код или None если нет/истёк
        """
        now = datetime.utcnow()
        code = self.db.query(AdminCode).filter(
            AdminCode.expires_at > now,
            AdminCode.is_used == False
        ).order_by(AdminCode.created_at.desc()).first()
        return code

    def generate_new_code(self) -> AdminCode:
        """
        Сгенерировать новый код и сохранить в БД.

        Returns:
            Новый объект AdminCode
        """
        # Деактивировать все старые коды
        self.db.query(AdminCode).filter(
            AdminCode.is_used == False
        ).update({"is_used": True})

        # Создать новый код
        code_str = generate_admin_code(length=8)
        admin_code = AdminCode(
            code=code_str,
            created_at=datetime.utcnow(),
            expires_at=datetime.utcnow() + timedelta(hours=24),
            is_used=False
        )
        self.db.add(admin_code)
        self.db.commit()
        self.db.refresh(admin_code)

        return admin_code

    def verify_code(self, code: str) -> bool:
        """
        Проверить введённый код.

        Args:
            code: Код для проверки

        Returns:
            True если код верный и активный
        """
        active_code = self.get_active_code()
        if active_code and active_code.code == code:
            # Помечаем как использованный
            active_code.is_used = True
            self.db.commit()
            return True
        return False

    async def generate_and_send(self) -> bool:
        """
        Сгенерировать новый код и отправить в Telegram.

        Returns:
            True если код создан и отправлен
        """
        admin_code = self.generate_new_code()
        sent = await telegram_service.send_admin_code(admin_code.code)

        if not sent:
            print("⚠️ Не удалось отправить код администратора в Telegram")

        return sent

    def should_regenerate(self) -> bool:
        """
        Проверить нужно ли сгенерировать новый код.

        Returns:
            True если нет активного кода
        """
        active = self.get_active_code()
        return active is None