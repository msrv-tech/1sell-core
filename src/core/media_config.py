"""Конфигурация медиа системы"""
from __future__ import annotations

import os
from enum import Enum
from typing import Optional


class MediaBackend(str, Enum):
    """Типы бэкендов для медиа"""
    S3 = "s3"
    LOCAL = "local"


class MediaConfig:
    """Конфигурация медиа системы"""
    
    def __init__(self):
        # Бэкенд для хранения медиа (s3 или local)
        backend_str = os.getenv("MEDIA_BACKEND", "local")
        try:
            self.backend = MediaBackend(backend_str.lower())
        except ValueError:
            raise ValueError(f"Неизвестный MEDIA_BACKEND: {backend_str}. Доступные: s3, local")
        
        # Базовый URL для публичного доступа к медиа
        self.base_url = os.getenv("MEDIA_BASE_URL", "http://localhost:8000/media")
        
        # S3/MinIO настройки (используются только при backend=s3)
        self.s3_endpoint = os.getenv("S3_ENDPOINT", "http://localhost:9000")
        self.s3_access_key = os.getenv("S3_ACCESS_KEY", "minioadmin")
        self.s3_secret_key = os.getenv("S3_SECRET_KEY", "minioadmin")
        self.s3_bucket = os.getenv("S3_BUCKET", "1sell-media")
        self.s3_region = os.getenv("S3_REGION", "us-east-1")
        
        # Локальное хранение (используется только при backend=local)
        self.local_path = os.getenv("MEDIA_LOCAL_PATH", "/app/media")
        
        # Настройки presigned URL
        self.presigned_ttl_minutes = int(os.getenv("MEDIA_PRESIGNED_TTL_MINUTES", "5"))
        
        # Разрешенные типы файлов
        self.allowed_extensions = {
            ".jpg", ".jpeg", ".png", ".gif", ".webp", ".svg",
            ".mp4", ".webm", ".mov", ".avi",
            ".pdf", ".doc", ".docx", ".txt"
        }
        
        # Максимальный размер файла (в байтах)
        self.max_file_size = int(os.getenv("MEDIA_MAX_FILE_SIZE", str(10 * 1024 * 1024)))  # 10MB по умолчанию
    
    def is_s3_backend(self) -> bool:
        """Проверяет, используется ли S3 бэкенд"""
        return self.backend == MediaBackend.S3
    
    def is_local_backend(self) -> bool:
        """Проверяет, используется ли локальный бэкенд"""
        return self.backend == MediaBackend.LOCAL


# Глобальный экземпляр конфигурации
media_config = MediaConfig()
