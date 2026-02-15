"""
Обработчики команд и сообщений Telegram бота.

Команды:
/start — приветствие и инструкции
/link <email> — привязка аккаунта CRM
/status — статус привязки аккаунта
/admin_code — получить код для входа админа
/help — справка
/app — открыть Mini App
"""

import logging
from aiogram import Dispatcher, types, F
from aiogram.filters import Command, CommandStart
from aiogram.types import (
    WebAppInfo, InlineKeyboardMarkup, InlineKeyboardButton,
    ReplyKeyboardMarkup, KeyboardButton, WebAppData
)

from app.config import settings
from app.database import SessionLocal
from app.models.user import User
from app.services.admin_code_service import AdminCodeService

logger = logging.getLogger(__name__)


def register_handlers(dp: Dispatcher):
    """Регистрация всех обработчиков"""

    @dp.message(CommandStart())
    async def cmd_start(message: types.Message):
        """Обработчик команды /start"""
        keyboard = InlineKeyboardMarkup(inline_keyboard=[])

        # Кнопка Mini App
        if settings.FRONTEND_URL:
            keyboard.inline_keyboard.append([
                InlineKeyboardButton(
                    text="🚀 Открыть CRM",
                    web_app=WebAppInfo(url=settings.FRONTEND_URL)
                )
            ])

        keyboard.inline_keyboard.append([
            InlineKeyboardButton(
                text="📖 Помощь",
                callback_data="help"
            )
        ])

        await message.answer(
            "👋 <b>Добро пожаловать в Declarant CRM Bot!</b>\n\n"
            "Этот бот помогает вам:\n"
            "• 🔗 Привязать аккаунт CRM\n"
            "• 🔔 Получать уведомления\n"
            "• 🔐 Подтверждать действия безопасности\n"
            "• 📱 Открывать CRM прямо в Telegram\n\n"
            "<b>Для начала привяжите аккаунт:</b>\n"
            "Отправьте команду /link ваш_email@example.com\n\n"
            "Ваш Telegram Chat ID: <code>{}</code>".format(message.from_user.id),
            reply_markup=keyboard
        )

    @dp.message(Command("link"))
    async def cmd_link(message: types.Message):
        """
        Привязка аккаунта CRM к Telegram.
        Формат: /link email@example.com
        """
        args = message.text.split(maxsplit=1)
        if len(args) < 2:
            await message.answer(
                "❌ Укажите email вашего аккаунта CRM:\n"
                "<code>/link ваш_email@example.com</code>"
            )
            return

        email = args[1].strip()

        db = SessionLocal()
        try:
            user = db.query(User).filter(User.email == email).first()

            if not user:
                await message.answer(
                    "❌ Аккаунт с такой электронной почтой не найден.\n"
                    "Проверьте правильность email."
                )
                return

            # Проверка: не привязан ли уже к другому
            chat_id = str(message.from_user.id)
            existing = db.query(User).filter(
                User.telegram_chat_id == chat_id,
                User.id != user.id
            ).first()

            if existing:
                await message.answer(
                    "⚠️ Этот Telegram аккаунт уже привязан к другому пользователю.\n"
                    f"Привязан к: {existing.full_name} ({existing.email})"
                )
                return

            if user.telegram_chat_id == chat_id:
                await message.answer(
                    "✅ Ваш аккаунт уже привязан!\n"
                    f"👤 {user.full_name}\n"
                    f"📧 {user.email}"
                )
                return

            # Привязка
            user.telegram_chat_id = chat_id
            db.commit()

            keyboard = InlineKeyboardMarkup(inline_keyboard=[])
            if settings.FRONTEND_URL:
                keyboard.inline_keyboard.append([
                    InlineKeyboardButton(
                        text="🚀 Открыть CRM",
                        web_app=WebAppInfo(url=settings.FRONTEND_URL)
                    )
                ])

            await message.answer(
                "✅ <b>Аккаунт успешно привязан!</b>\n\n"
                f"👤 {user.full_name}\n"
                f"📧 {user.email}\n"
                f"📞 {user.phone}\n\n"
                "Теперь вы будете получать уведомления и сможете "
                "подтверждать действия безопасности через этот бот.",
                reply_markup=keyboard
            )

        except Exception as e:
            logger.error(f"Ошибка привязки аккаунта: {e}")
            await message.answer("❌ Произошла ошибка. Попробуйте позже.")
        finally:
            db.close()

    @dp.message(Command("status"))
    async def cmd_status(message: types.Message):
        """Проверка статуса привязки аккаунта"""
        chat_id = str(message.from_user.id)

        db = SessionLocal()
        try:
            user = db.query(User).filter(
                User.telegram_chat_id == chat_id
            ).first()

            if not user:
                await message.answer(
                    "❌ Аккаунт не привязан.\n"
                    "Используйте /link email@example.com"
                )
                return

            from app.models.company import CompanyMember, Company

            membership = db.query(CompanyMember).filter(
                CompanyMember.user_id == user.id,
                CompanyMember.is_active == True
            ).first()

            company_info = "Не состоит в фирме"
            if membership:
                company = db.query(Company).filter(
                    Company.id == membership.company_id
                ).first()
                if company:
                    role_names = {
                        "director": "Директор",
                        "senior": "Старший",
                        "employee": "Сотрудник"
                    }
                    company_info = (
                        f"🏢 {company.name}\n"
                        f"📋 ИНН: {company.inn}\n"
                        f"👔 Роль: {role_names.get(membership.role, membership.role)}"
                    )

            status_icon = "🟢" if user.is_active else "🔴"
            blocked_text = ""
            if membership and membership.is_blocked:
                status_icon = "🔴"
                blocked_text = "\n⚠️ <b>Аккаунт заблокирован</b>"

            await message.answer(
                f"{status_icon} <b>Статус аккаунта</b>\n\n"
                f"👤 {user.full_name}\n"
                f"📧 {user.email}\n"
                f"📞 {user.phone}\n"
                f"🔔 Звук: {'вкл' if user.sound_enabled else 'выкл'}\n\n"
                f"{company_info}"
                f"{blocked_text}"
            )

        except Exception as e:
            logger.error(f"Ошибка получения статуса: {e}")
            await message.answer("❌ Произошла ошибка. Попробуйте позже.")
        finally:
            db.close()

    @dp.message(Command("admin_code"))
    async def cmd_admin_code(message: types.Message):
        """
        Получить код для входа администратора.
        Доступно только для Chat ID, указанного в настройках.
        """
        chat_id = str(message.from_user.id)

        if chat_id != settings.ADMIN_TELEGRAM_CHAT_ID:
            await message.answer("❌ У вас нет доступа к этой команде.")
            return

        db = SessionLocal()
        try:
            service = AdminCodeService(db)

            # Проверяем есть ли активный код
            active = service.get_active_code()

            if active:
                from datetime import datetime
                remaining = active.expires_at - datetime.utcnow()
                hours = int(remaining.total_seconds() // 3600)
                minutes = int((remaining.total_seconds() % 3600) // 60)

                await message.answer(
                    "🔐 <b>Текущий код для входа</b>\n\n"
                    f"Код: <code>{active.code}</code>\n\n"
                    f"⏰ Действителен ещё: {hours}ч {minutes}мин\n"
                    "⚠️ Никому не сообщайте этот код!"
                )
            else:
                # Генерируем новый
                new_code = service.generate_new_code()
                await message.answer(
                    "🔐 <b>Новый код для входа</b>\n\n"
                    f"Код: <code>{new_code.code}</code>\n\n"
                    "⏰ Действителен 24 часа\n"
                    "⚠️ Никому не сообщайте этот код!"
                )

        except Exception as e:
            logger.error(f"Ошибка генерации кода: {e}")
            await message.answer("❌ Произошла ошибка. Попробуйте позже.")
        finally:
            db.close()

    @dp.message(Command("help"))
    async def cmd_help(message: types.Message):
        """Справка по командам"""
        await message.answer(
            "📖 <b>Команды бота</b>\n\n"
            "/start — Запустить бота\n"
            "/link email — Привязать аккаунт CRM\n"
            "/status — Статус аккаунта\n"
            "/admin_code — Код для входа админа\n"
            "/app — Открыть CRM в Telegram\n"
            "/help — Эта справка\n\n"
            "<b>Как привязать аккаунт:</b>\n"
            "1. Зарегистрируйтесь в CRM\n"
            "2. Отправьте /link ваш_email@example.com\n"
            "3. Готово! Теперь вы получаете уведомления\n\n"
            "<b>Зачем нужна привязка:</b>\n"
            "• Получать уведомления о новых задачах\n"
            "• Подтверждать смену пароля и email\n"
            "• Открывать CRM прямо в Telegram"
        )

    @dp.message(Command("app"))
    async def cmd_app(message: types.Message):
        """Открыть Mini App"""
        if not settings.FRONTEND_URL:
            await message.answer("❌ CRM не настроен для мобильного доступа.")
            return

        keyboard = InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(
                text="🚀 Открыть CRM",
                web_app=WebAppInfo(url=settings.FRONTEND_URL)
            )]
        ])

        await message.answer(
            "📱 <b>Нажмите кнопку ниже для открытия CRM</b>",
            reply_markup=keyboard
        )

    @dp.callback_query(F.data == "help")
    async def callback_help(callback: types.CallbackQuery):
        """Обработка нажатия кнопки Помощь"""
        await callback.answer()
        await callback.message.answer(
            "📖 <b>Команды бота</b>\n\n"
            "/start — Запустить бота\n"
            "/link email — Привязать аккаунт CRM\n"
            "/status — Статус аккаунта\n"
            "/app — Открыть CRM\n"
            "/help — Справка"
        )

    # ─── Обработка данных от Mini App ───
    @dp.message(F.web_app_data)
    async def handle_web_app_data(message: types.Message):
        """
        Обработка данных, переданных из Mini App.
        Используется для авторизации через Telegram.
        """
        data = message.web_app_data.data
        logger.info(f"Получены данные от Mini App: {data}")

        await message.answer(
            "✅ Данные получены от CRM"
        )

    # ─── Обработка неизвестных сообщений ───
    @dp.message()
    async def handle_unknown(message: types.Message):
        """Обработка любых неизвестных сообщений"""
        await message.answer(
            "🤔 Не понимаю эту команду.\n"
            "Используйте /help для списка доступных команд."
        )