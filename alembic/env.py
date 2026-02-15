"""
Конфигурация Alembic для миграций базы данных.

Читает DATABASE_URL из переменных окружения.
Импортирует все модели для автогенерации миграций.
"""

from logging.config import fileConfig
from sqlalchemy import engine_from_config, pool
from alembic import context
import os
import sys

# Добавляем корень проекта в путь
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.config import settings
from app.database import Base

# Импортируем ВСЕ модели чтобы Alembic их видел
from app.models import (
    User, AdminCode,
    Company, CompanyMember,
    Declaration, DeclarationVehicle, DeclarationAttachment, DeclarationGroup,
    Certificate, CertificateFile, CertificateAttachment,
    CertificateAction, CertificateDeclaration,
    Task, TaskAttachment, TaskHistory,
    Document, Folder, FolderAccess,
    Client, ClientAccess,
    Partnership,
    Request, Notification,
)

# Конфиг Alembic
config = context.config

# Логирование
if config.config_file_name is not None:
    fileConfig(config.config_file_name)

# Целевые метаданные для autogenerate
target_metadata = Base.metadata

# Переопределяем URL из .env
config.set_main_option("sqlalchemy.url", settings.DATABASE_URL)


def run_migrations_offline() -> None:
    """
    Миграции в offline-режиме.
    Генерирует SQL-скрипт без подключения к базе.
    """
    url = config.get_main_option("sqlalchemy.url")
    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    """
    Миграции в online-режиме.
    Подключается к базе и применяет миграции.
    """
    connectable = engine_from_config(
        config.get_section(config.config_ini_section, {}),
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            compare_type=True,         # Сравнивать типы колонок
            compare_server_default=True  # Сравнивать значения по умолчанию
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()