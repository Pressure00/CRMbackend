"""
Сервис отправки сообщений в Telegram.

Используется для:
- Отправки уведомлений пользователям через Telegram-бота
- Отправки кода администратору каждые 24 часа
- Подтверждения смены пароля/почты
"""

import aiohttp
from typing import Optional
from app.config import settings


class TelegramService:
    """Сервис для работы с Telegram Bot API"""

    def __init__(self):
        self.bot_token = settings.TELEGRAM_BOT_TOKEN
        self.admin_chat_id = settings.ADMIN_TELEGRAM_CHAT_ID
        self.base_url = f"https://api.telegram.org/bot{self.bot_token}"

    async def send_message(
        self,
        chat_id: str,
        text: str,
        parse_mode: str = "HTML"
    ) -> bool:
        """
        Отправить сообщение в Telegram.

        Args:
            chat_id: ID чата
            text: Текст сообщения
            parse_mode: Формат текста (HTML, Markdown)

        Returns:
            True если отправлено успешно
        """
        if not self.bot_token:
            return False

        url = f"{self.base_url}/sendMessage"
        payload = {
            "chat_id": chat_id,
            "text": text,
            "parse_mode": parse_mode
        }

        try:
            async with aiohttp.ClientSession() as session:
                async with session.post(url, json=payload) as resp:
                    return resp.status == 200
        except Exception as e:
            print(f"❌ Ошибка отправки в Telegram: {e}")
            return False

    async def send_admin_code(self, code: str) -> bool:
        """
        Отправить код для входа администратору.

        Args:
            code: Одноразовый код

        Returns:
            True если отправлено
        """
        text = (
            "🔐 <b>Код для входа в CRM</b>\n\n"
            f"Ваш код: <code>{code}</code>\n\n"
            "⏰ Код действителен 24 часа.\n"
            "⚠️ Никому не сообщайте этот код!"
        )
        return await self.send_message(self.admin_chat_id, text)

    async def send_notification(
        self,
        chat_id: str,
        title: str,
        message: Optional[str] = None
    ) -> bool:
        """
        Отправить уведомление пользователю.

        Args:
            chat_id: Telegram Chat ID пользователя
            title: Заголовок уведомления
            message: Текст уведомления

        Returns:
            True если отправлено
        """
        text = f"🔔 <b>{title}</b>"
        if message:
            text += f"\n\n{message}"
        return await self.send_message(chat_id, text)

    async def send_confirmation_code(
        self,
        chat_id: str,
        action: str,
        code: str
    ) -> bool:
        """
        Отправить код подтверждения для смены пароля/почты.

        Args:
            chat_id: Telegram Chat ID пользователя
            action: Описание действия
            code: Код подтверждения

        Returns:
            True если отправлено
        """
        text = (
            f"🔑 <b>Подтверждение действия</b>\n\n"
            f"Действие: {action}\n"
            f"Код подтверждения: <code>{code}</code>\n\n"
            "⚠️ Если вы не запрашивали это действие, "
            "проигнорируйте это сообщение."
        )
        return await self.send_message(chat_id, text)

    async def send_admin_message_to_user(
        self,
        chat_id: str,
        message: str
    ) -> bool:
        """
        Отправить сообщение от администратора пользователю.

        Args:
            chat_id: Telegram Chat ID пользователя
            message: Текст сообщения

        Returns:
            True если отправлено
        """
        text = (
            "📩 <b>Сообщение от администратора CRM</b>\n\n"
            f"{message}"
        )
        return await self.send_message(chat_id, text)

    async def send_block_notification(
        self,
        chat_id: str,
        reason: Optional[str] = None
    ) -> bool:
        """
        Уведомить пользователя о блокировке.

        Args:
            chat_id: Telegram Chat ID
            reason: Причина блокировки

        Returns:
            True если отправлено
        """
        text = "🚫 <b>Ваш аккаунт заблокирован</b>\n\n"
        if reason:
            text += f"Причина: {reason}\n\n"
        text += "Для уточнения свяжитесь с директором вашей фирмы."
        return await self.send_message(chat_id, text)


# Глобальный экземпляр
telegram_service = TelegramService()