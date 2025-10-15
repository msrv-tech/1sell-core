"""Статический endpoint для медиа файлов"""
from __future__ import annotations

import os
from pathlib import Path
from typing import Optional
from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import FileResponse

from ..media_config import media_config


router = APIRouter(prefix="/media", tags=["media"])


@router.get(
    "/{file_path:path}",
    summary="Получить медиа файл",
    description=(
        "English: Serves media files in local mode.\n\n"
        "Русский: Отдает медиа файлы в локальном режиме."
    ),
    responses={
        200: {"description": "Media file"},
        404: {"description": "File not found"},
    },
)
def get_media_file(
    file_path: str,
    request: Request,
) -> FileResponse:
    """Отдает медиа файл в локальном режиме"""
    # Проверяем, что используется локальный режим
    if not media_config.is_local_backend():
        raise HTTPException(
            status_code=404,
            detail={
                "code": "media_not_found",
                "message": "Медиа файлы недоступны в S3 режиме"
            }
        )
    
    # Безопасность: проверяем путь
    if ".." in file_path or file_path.startswith("/"):
        raise HTTPException(
            status_code=400,
            detail={
                "code": "invalid_path",
                "message": "Некорректный путь к файлу"
            }
        )
    
    # Формируем полный путь к файлу
    full_path = Path(media_config.local_path) / file_path
    
    # Проверяем существование файла
    if not full_path.exists() or not full_path.is_file():
        raise HTTPException(
            status_code=404,
            detail={
                "code": "media_not_found",
                "message": "Медиа файл не найден"
            }
        )
    
    # Проверяем, что файл находится в разрешенной директории
    try:
        full_path.resolve().relative_to(Path(media_config.local_path).resolve())
    except ValueError:
        raise HTTPException(
            status_code=400,
            detail={
                "code": "invalid_path",
                "message": "Файл находится вне разрешенной директории"
            }
        )
    
    # Определяем MIME тип
    import mimetypes
    content_type, _ = mimetypes.guess_type(str(full_path))
    if not content_type:
        content_type = "application/octet-stream"
    
    return FileResponse(
        path=str(full_path),
        media_type=content_type,
        filename=Path(file_path).name
    )
