"""
Сервис работы с файлами.

Загрузка, удаление, валидация файлов.
Все файлы сохраняются в директории uploads/ с уникальными именами.
"""

import os
import shutil
from typing import Optional, Tuple
from fastapi import UploadFile, HTTPException, status
from datetime import datetime

from app.config import settings
from app.utils.security import generate_random_filename


class FileService:
    """Сервис для работы с файлами"""

    def __init__(self):
        self.upload_dir = settings.UPLOAD_DIR
        self.max_size = settings.MAX_FILE_SIZE_MB * 1024 * 1024  # В байтах

    def _ensure_dir(self, path: str):
        """Создать директорию если не существует"""
        os.makedirs(path, exist_ok=True)

    def get_company_dir(self, company_id: int) -> str:
        """Получить директорию фирмы"""
        path = os.path.join(self.upload_dir, f"company_{company_id}")
        self._ensure_dir(path)
        return path

    def get_user_dir(self, company_id: int, user_id: int) -> str:
        """Получить директорию пользователя внутри фирмы"""
        path = os.path.join(
            self.upload_dir,
            f"company_{company_id}",
            f"user_{user_id}"
        )
        self._ensure_dir(path)
        return path

    def get_certificates_dir(self, company_id: int) -> str:
        """Получить директорию для файлов сертификатов"""
        path = os.path.join(
            self.upload_dir,
            f"company_{company_id}",
            "certificates"
        )
        self._ensure_dir(path)
        return path

    def get_avatars_dir(self) -> str:
        """Получить директорию для аватаров"""
        path = os.path.join(self.upload_dir, "avatars")
        self._ensure_dir(path)
        return path

    async def save_file(
        self,
        file: UploadFile,
        directory: str,
        allowed_extensions: Optional[list] = None
    ) -> Tuple[str, str, int, str]:
        """
        Сохранить загруженный файл.

        Args:
            file: Загружаемый файл
            directory: Директория для сохранения
            allowed_extensions: Допустимые расширения (None = любые)

        Returns:
            Кортеж (saved_filename, file_path, file_size, mime_type)

        Raises:
            HTTPException 400 — файл слишком большой или недопустимое расширение
        """
        if not file.filename:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Файл не имеет имени"
            )

        # Проверка расширения
        if allowed_extensions:
            ext = file.filename.rsplit(".", 1)[-1].lower() if "." in file.filename else ""
            if ext not in allowed_extensions:
                raise HTTPException(
                    status_code=status.HTTP_400_BAD_REQUEST,
                    detail=f"Недопустимое расширение файла. Разрешены: {', '.join(allowed_extensions)}"
                )

        # Читаем содержимое файла
        content = await file.read()
        file_size = len(content)

        # Проверка размера
        if file_size > self.max_size:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=f"Файл слишком большой. Максимум: {settings.MAX_FILE_SIZE_MB} МБ"
            )

        # Генерация уникального имени
        saved_filename = generate_random_filename(file.filename)
        file_path = os.path.join(directory, saved_filename)

        # Сохранение
        self._ensure_dir(directory)
        with open(file_path, "wb") as f:
            f.write(content)

        mime_type = file.content_type or "application/octet-stream"

        return saved_filename, file_path, file_size, mime_type

    async def save_avatar(self, file: UploadFile) -> str:
        """
        Сохранить аватар пользователя.

        Args:
            file: Загружаемое изображение

        Returns:
            Путь к сохранённому файлу

        Raises:
            HTTPException 400 — файл не изображение или слишком большой
        """
        allowed = ["jpg", "jpeg", "png", "gif", "webp"]
        directory = self.get_avatars_dir()

        saved_filename, file_path, file_size, mime_type = await self.save_file(
            file, directory, allowed_extensions=allowed
        )

        return file_path

    def delete_file(self, file_path: str) -> bool:
        """
        Удалить файл.

        Args:
            file_path: Путь к файлу

        Returns:
            True если файл удалён, False если не найден
        """
        try:
            if os.path.exists(file_path):
                os.remove(file_path)
                return True
            return False
        except Exception:
            return False

    def delete_directory(self, dir_path: str) -> bool:
        """
        Удалить директорию со всем содержимым.

        Args:
            dir_path: Путь к директории

        Returns:
            True если удалена, False при ошибке
        """
        try:
            if os.path.exists(dir_path):
                shutil.rmtree(dir_path)
                return True
            return False
        except Exception:
            return False

    def get_file_size_display(self, size_bytes: int) -> str:
        """
        Преобразовать размер файла в читаемый формат.

        Args:
            size_bytes: Размер в байтах

        Returns:
            Строка вида '1.5 МБ'
        """
        if size_bytes < 1024:
            return f"{size_bytes} Б"
        elif size_bytes < 1024 * 1024:
            return f"{size_bytes / 1024:.1f} КБ"
        elif size_bytes < 1024 * 1024 * 1024:
            return f"{size_bytes / (1024 * 1024):.1f} МБ"
        else:
            return f"{size_bytes / (1024 * 1024 * 1024):.1f} ГБ"


# Глобальный экземпляр
file_service = FileService()