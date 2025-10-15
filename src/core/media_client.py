"""Универсальный медиа клиент"""
from __future__ import annotations

import os
import uuid
from datetime import datetime, timedelta
from typing import Optional, Dict, Any, Union
from pathlib import Path

from .media_config import media_config, MediaBackend
from .s3_client import get_s3_client, S3MediaClient
from .local_client import get_local_client, LocalMediaClient


class MediaClient:
    """Универсальный клиент для работы с медиа"""
    
    def __init__(self):
        self.config = media_config
        self._s3_client: Optional[S3MediaClient] = None
        self._local_client: Optional[LocalMediaClient] = None
        
        # Инициализируем соответствующий клиент
        if self.config.is_s3_backend():
            self._s3_client = get_s3_client()
        elif self.config.is_local_backend():
            self._local_client = get_local_client()
        else:
            raise ValueError(f"Неподдерживаемый бэкенд: {self.config.backend}")
    
    def generate_presigned_upload_url(
        self, 
        filename: str,
        content_type: Optional[str] = None,
        ttl_minutes: Optional[int] = None
    ) -> Dict[str, Any]:
        """Генерирует presigned URL для загрузки файла"""
        # Генерируем уникальный ключ для файла
        object_key = self._generate_object_key(filename)
        
        if self._s3_client:
            return self._s3_client.generate_presigned_upload_url(
                object_key, content_type, ttl_minutes
            )
        elif self._local_client:
            return self._local_client.generate_presigned_upload_url(
                object_key, content_type, ttl_minutes
            )
        else:
            raise RuntimeError("Медиа клиент не инициализирован")
    
    def delete_object(self, object_key: str) -> bool:
        """Удаляет объект"""
        if self._s3_client:
            return self._s3_client.delete_object(object_key)
        elif self._local_client:
            return self._local_client.delete_object(object_key)
        else:
            raise RuntimeError("Медиа клиент не инициализирован")
    
    def object_exists(self, object_key: str) -> bool:
        """Проверяет существование объекта"""
        if self._s3_client:
            return self._s3_client.object_exists(object_key)
        elif self._local_client:
            return self._local_client.object_exists(object_key)
        else:
            raise RuntimeError("Медиа клиент не инициализирован")
    
    def get_object_metadata(self, object_key: str) -> Optional[Dict[str, Any]]:
        """Получает метаданные объекта"""
        if self._s3_client:
            return self._s3_client.get_object_metadata(object_key)
        elif self._local_client:
            return self._local_client.get_object_metadata(object_key)
        else:
            raise RuntimeError("Медиа клиент не инициализирован")
    
    def get_public_url(self, object_key: str) -> str:
        """Получает публичный URL для объекта"""
        return f"{self.config.base_url.rstrip('/')}/{object_key}"
    
    def _generate_object_key(self, filename: str) -> str:
        """Генерирует уникальный ключ для файла"""
        # Извлекаем расширение
        path = Path(filename)
        extension = path.suffix.lower()
        
        # Генерируем уникальный ID
        unique_id = uuid.uuid4().hex
        
        # Создаем структуру папок по дате
        now = datetime.now()
        date_path = now.strftime("%Y/%m/%d")
        
        # Формируем ключ: media/YYYY/MM/DD/unique_id.ext
        object_key = f"media/{date_path}/{unique_id}{extension}"
        
        return object_key
    
    def validate_file(self, filename: str, content_type: Optional[str] = None) -> Dict[str, Any]:
        """Валидирует файл перед загрузкой"""
        errors = []
        
        # Проверяем расширение
        path = Path(filename)
        extension = path.suffix.lower()
        if extension not in self.config.allowed_extensions:
            errors.append(f"Неподдерживаемое расширение: {extension}")
        
        # Проверяем имя файла
        if not filename or len(filename) > 255:
            errors.append("Некорректное имя файла")
        
        # Проверяем наличие запрещенных символов
        forbidden_chars = ['<', '>', ':', '"', '|', '?', '*', '\\', '/']
        if any(char in filename for char in forbidden_chars):
            errors.append("Имя файла содержит запрещенные символы")
        
        return {
            'valid': len(errors) == 0,
            'errors': errors,
            'extension': extension,
            'content_type': content_type
        }


# Глобальный экземпляр медиа клиента
def get_media_client() -> MediaClient:
    """Получает глобальный экземпляр медиа клиента"""
    return MediaClient()
