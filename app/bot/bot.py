"""
Telegram бот с корректной остановкой и защитой от дублей.
"""

import asyncio
import logging
from datetime import datetime, timedelta

from aiogram import Bot, Dispatcher, types
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton,
    MenuButtonWebApp, BotCommand
)
from aiogram.enums import ParseMode

from app.config import settings
from app.bot.handlers import register_handlers

logger = logging.getLogger(__name__)

# ─── Инициализация ───
bot: Bot = None
dp: Dispatcher = None


def create_bot():
    """Создать экземпляры бота и диспетчера"""
    global bot, dp
    
    if not settings.TELEGRAM_BOT_TOKEN:
        logger.warning("⚠️ TELEGRAM_BOT_TOKEN не установлен")
        return False
    
    bot = Bot(
        token=settings.TELEGRAM_BOT_TOKEN,
        parse_mode=ParseMode.HTML
    )
    dp = Dispatcher()
    register_handlers(dp)
    return True


async def setup_bot():
    """Настройка бота: команды и меню"""
    if not bot:
        return

    try:
        # Устанавливаем команды
        commands = [
            BotCommand(command="start", description="Запустить бота"),
            BotCommand(command="link", description="Привязать аккаунт CRM"),
            BotCommand(command="status", description="Статус аккаунта"),
            BotCommand(command="admin_code", description="Получить код админа"),
            BotCommand(command="help", description="Помощь"),
            BotCommand(command="app", description="Открыть CRM"),
        ]
        await bot.set_my_commands(commands)

        # Mini App кнопка
        if settings.FRONTEND_URL:
            try:
                await bot.set_chat_menu_button(
                    menu_button=MenuButtonWebApp(
                        text="Открыть CRM",
                        web_app=WebAppInfo(url=settings.FRONTEND_URL)
                    )
                )
            except Exception as e:
                logger.warning(f"Menu Button: {e}")

        logger.info("✅ Telegram бот настроен")
    except Exception as e:
        logger.error(f"Ошибка настройки бота: {e}")


async def start_polling():
    """Запуск polling с защитой от конфликтов"""
    if not bot or not dp:
        return

    try:
        # ─── КЛЮЧЕВОЕ: удаляем вебхук и сбрасываем старые updates ───
        await bot.delete_webhook(drop_pending_updates=True)
        logger.info("🔄 Вебхук удалён, старые обновления сброшены")
        
        # Небольшая задержка чтобы предыдущий инстанс успел отключиться
        await asyncio.sleep(2)
        
        logger.info("🚀 Бот запущен в режиме polling")
        await dp.start_polling(
            bot,
            allowed_updates=dp.resolve_used_update_types(),
            close_bot_session=False  # Не закрываем сессию при остановке polling
        )
    except Exception as e:
        logger.error(f"Ошибка polling: {e}")


async def stop_bot():
    """Корректная остановка бота"""
    global bot, dp
    
    try:
        if dp:
            await dp.stop_polling()
            logger.info("Polling остановлен")
    except Exception:
        pass
    
    try:
        if bot:
            await bot.session.close()
            logger.info("Сессия бота закрыта")
    except Exception:
        pass
    
    logger.info("🛑 Бот остановлен")


async def send_notification_to_user(
    chat_id: str,
    title: str,
    message: str = None
):
    """Отправить уведомление пользователю"""
    if not bot or not chat_id:
        return False

    try:
        text = f"🔔 <b>{title}</b>"
        if message:
            text += f"\n\n{message}"

        keyboard = None
        if settings.FRONTEND_URL:
            keyboard = InlineKeyboardMarkup(inline_keyboard=[
                [InlineKeyboardButton(
                    text="Открыть CRM",
                    web_app=WebAppInfo(url=settings.FRONTEND_URL)
                )]
            ])

        await bot.send_message(
            chat_id=chat_id,
            text=text,
            reply_markup=keyboard
        )
        return True
    except Exception as e:
        logger.error(f"Ошибка отправки: {e}")
        return False


async def admin_code_scheduler():
    """Генерация кода админа каждые 24 часа"""
    from app.database import SessionLocal
    from app.services.admin_code_service import AdminCodeService

    # Ждём 10 секунд после старта
    await asyncio.sleep(10)

    while True:
        try:
            db = SessionLocal()
            service = AdminCodeService(db)

            if service.should_regenerate():
                await service.generate_and_send()
                logger.info("✅ Новый код админа сгенерирован")

            db.close()
        except Exception as e:
            logger.error(f"Ошибка генерации кода: {e}")

        # Проверяем каждый час
        await asyncio.sleep(3600)