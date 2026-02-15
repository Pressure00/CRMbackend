"""
Главный файл приложения FastAPI.
"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from contextlib import asynccontextmanager
import asyncio
import os
import logging

from app.config import settings

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s - %(name)s - %(levelname)s - %(message)s"
)
logger = logging.getLogger(__name__)

os.makedirs(settings.UPLOAD_DIR, exist_ok=True)

# Фоновые задачи
_background_tasks = []


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Lifecycle"""
    global _background_tasks

    # ─── База данных ───
    try:
        from app.database import engine, Base
        from app.models import (
            User, AdminCode, Company, CompanyMember,
            Declaration, DeclarationVehicle, DeclarationAttachment,
            DeclarationGroup, Certificate, CertificateFile,
            CertificateAttachment, CertificateAction,
            CertificateDeclaration, Task, TaskAttachment,
            TaskHistory, Document, Folder, FolderAccess,
            Client, ClientAccess, Partnership, Request, Notification
        )
        Base.metadata.create_all(bind=engine)
        logger.info("✅ База данных инициализирована")
    except Exception as e:
        logger.error(f"❌ Ошибка БД: {e}")

    # ─── Telegram бот ───
    if settings.TELEGRAM_BOT_TOKEN and settings.BOT_ENABLED:
        try:
            from app.bot.bot import (
                create_bot, setup_bot, start_polling,
                admin_code_scheduler
            )

            if create_bot():
                await setup_bot()

                # Запускаем polling в фоне
                polling_task = asyncio.create_task(start_polling())
                _background_tasks.append(polling_task)

                # Планировщик кода админа
                code_task = asyncio.create_task(admin_code_scheduler())
                _background_tasks.append(code_task)

                logger.info("✅ Telegram бот запущен")
        except Exception as e:
            logger.error(f"❌ Ошибка бота: {e}")
    else:
        if not settings.TELEGRAM_BOT_TOKEN:
            logger.warning("⚠️ TELEGRAM_BOT_TOKEN не установлен")
        if not settings.BOT_ENABLED:
            logger.info("ℹ️ Бот отключён (BOT_ENABLED=False)")

    yield

    # ─── Остановка ───
    logger.info("🛑 Останавливаем приложение...")

    # Отменяем фоновые задачи
    for task in _background_tasks:
        task.cancel()
        try:
            await task
        except asyncio.CancelledError:
            pass

    # Останавливаем бота
    if settings.TELEGRAM_BOT_TOKEN and settings.BOT_ENABLED:
        try:
            from app.bot.bot import stop_bot
            await stop_bot()
        except Exception:
            pass

    logger.info("🛑 Приложение остановлено")


# ─── FastAPI ───
app = FastAPI(
    title=settings.APP_NAME,
    description="CRM для декларантов и сертификатчиков",
    version="1.0.0",
    lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.FRONTEND_URL,
        "http://localhost:3000",
        "http://localhost:5173",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.mount("/uploads", StaticFiles(directory=settings.UPLOAD_DIR), name="uploads")

# ─── Роутеры ───
from app.routers import (
    auth, admin, dashboard, declaration, certificate,
    task, document, client, partnership, request,
    employee, notification, settings as settings_router
)

app.include_router(auth.router, prefix="/api/auth", tags=["Авторизация"])
app.include_router(admin.router, prefix="/api/admin", tags=["Админ"])
app.include_router(dashboard.router, prefix="/api/dashboard", tags=["Дашборд"])
app.include_router(declaration.router, prefix="/api/declarations", tags=["Декларации"])
app.include_router(certificate.router, prefix="/api/certificates", tags=["Сертификаты"])
app.include_router(task.router, prefix="/api/tasks", tags=["Задачи"])
app.include_router(document.router, prefix="/api/documents", tags=["Документы"])
app.include_router(client.router, prefix="/api/clients", tags=["Клиенты"])
app.include_router(partnership.router, prefix="/api/partnerships", tags=["Сотрудничество"])
app.include_router(request.router, prefix="/api/requests", tags=["Запросы"])
app.include_router(employee.router, prefix="/api/employees", tags=["Сотрудники"])
app.include_router(notification.router, prefix="/api/notifications", tags=["Уведомления"])
app.include_router(settings_router.router, prefix="/api/settings", tags=["Настройки"])


@app.get("/")
def root():
    return {
        "app": settings.APP_NAME,
        "version": "1.0.0",
        "status": "running",
        "docs": "/docs"
    }


@app.get("/api/health")
def health_check():
    """Проверка здоровья"""
    db_status = "unknown"
    try:
        from sqlalchemy import text
        from app.database import SessionLocal
        db = SessionLocal()
        db.execute(text("SELECT 1"))
        db.close()
        db_status = "connected"
    except Exception as e:
        db_status = f"error: {str(e)[:100]}"

    return {
        "status": "running",
        "database": db_status,
        "bot_enabled": settings.BOT_ENABLED,
        "bot_token_set": bool(settings.TELEGRAM_BOT_TOKEN),
    }


if __name__ == "__main__":
    import uvicorn
    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=settings.PORT,
        reload=settings.DEBUG
    )