"""Дополнительные API для работы с медиа (attach/delete)"""
from __future__ import annotations

from typing import Optional
from fastapi import APIRouter, HTTPException, Header
from pydantic import BaseModel, Field

from ..media_client import get_media_client
from ..media_scope import managed_media_key, owns_media_key
from ..mw.tenant import get_tenant_id
from ..db import session_scope
from sqlalchemy import MetaData, Table, update, select
import json


router = APIRouter(prefix="/admin/media", tags=["admin", "media"])


class AttachMediaRequest(BaseModel):
    """Запрос на привязку медиа к сущности"""
    entity: str = Field(..., description="Тип сущности (product, offer)")
    entity_id: str = Field(..., description="ID сущности")
    kind: str = Field(..., description="Тип медиа (image, video)")
    url: str = Field(..., description="URL медиа файла")


class DeleteMediaRequest(BaseModel):
    """Запрос на удаление медиа"""
    entity: str = Field(..., description="Тип сущности (product, offer)")
    entity_id: str = Field(..., description="ID сущности")
    url: str = Field(..., description="URL медиа файла")


def _owned_object_key(url: str) -> str | None:
    key = managed_media_key(url)
    if key is not None and not owns_media_key(key, get_tenant_id()):
        raise HTTPException(404, detail="media_not_found")
    return key


@router.post(
    "/attach",
    summary="Привязать медиа к сущности",
    description=(
        "English: Attaches media URL to entity (product/offer).\n\n"
        "Русский: Привязывает URL медиа к сущности (продукт/предложение)."
    ),
    status_code=204,
    responses={
        204: {"description": "Media attached"},
        400: {"description": "Bad request"},
        404: {"description": "Entity not found"},
        422: {"description": "Validation error"},
        500: {"description": "Media service error"},
    },
)
def attach_media(
    request: AttachMediaRequest,
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id"),
    x_request_id: Optional[str] = Header(default=None, alias="X-Request-Id"),
    x_trace_id: Optional[str] = Header(default=None, alias="X-Trace-Id"),
) -> None:
    """Привязывает медиа к сущности"""
    try:
        # Валидируем entity
        if request.entity not in ["product", "offer"]:
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "invalid_entity",
                    "message": "Entity должен быть 'product' или 'offer'"
                }
            )
        
        # Валидируем kind
        if request.kind not in ["image", "video"]:
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "invalid_kind",
                    "message": "Kind должен быть 'image' или 'video'"
                }
            )
        
        _owned_object_key(request.url)

        # Проверяем существование сущности
        md = MetaData()
        with session_scope() as s:
            if request.entity == "product":
                t_entities = Table("products", md, autoload_with=s.bind)
            else:  # offer
                t_entities = Table("offers", md, autoload_with=s.bind)
            
            entity_exists = s.execute(
                select(t_entities.c.id).where(t_entities.c.id == request.entity_id).limit(1)
            ).first()
            
            if not entity_exists:
                raise HTTPException(
                    status_code=404,
                    detail={
                        "code": "entity_not_found",
                        "message": f"{request.entity} с ID {request.entity_id} не найден"
                    }
                )
            
            # Получаем текущие изображения
            current_images = s.execute(
                select(t_entities.c.images).where(t_entities.c.id == request.entity_id).with_for_update()
            ).first()
            
            images = []
            if current_images and current_images[0]:
                try:
                    images = json.loads(current_images[0]) if isinstance(current_images[0], str) else current_images[0]
                except (json.JSONDecodeError, TypeError):
                    images = []
            
            if not isinstance(images, list):
                images = []
            
            # Добавляем новый URL, если его еще нет
            if request.url not in images:
                images.append(request.url)
                
                # Обновляем сущность
                s.execute(
                    update(t_entities)
                    .where(t_entities.c.id == request.entity_id)
                    .values(images=images if request.entity == "offer" else json.dumps(images))
                )
        
    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={
                "code": "media_service_error",
                "message": f"Ошибка медиа сервиса: {str(e)}"
            }
        )


@router.post(
    "/delete",
    summary="Удалить медиа из сущности",
    description=(
        "English: Detaches media URL from entity and deletes object if owned.\n\n"
        "Русский: Отвязывает URL медиа от сущности и удаляет объект, если он принадлежит нам."
    ),
    status_code=204,
    responses={
        204: {"description": "Media deleted"},
        400: {"description": "Bad request"},
        404: {"description": "Entity not found"},
        422: {"description": "Validation error"},
        500: {"description": "Media service error"},
    },
)
def delete_media(
    request: DeleteMediaRequest,
    x_user_id: Optional[str] = Header(default=None, alias="X-User-Id"),
    x_request_id: Optional[str] = Header(default=None, alias="X-Request-Id"),
    x_trace_id: Optional[str] = Header(default=None, alias="X-Trace-Id"),
) -> None:
    """Удаляет медиа из сущности"""
    try:
        # Валидируем entity
        if request.entity not in ["product", "offer"]:
            raise HTTPException(
                status_code=422,
                detail={
                    "code": "invalid_entity",
                    "message": "Entity должен быть 'product' или 'offer'"
                }
            )
        
        object_key = _owned_object_key(request.url)

        # Проверяем существование сущности
        md = MetaData()
        with session_scope() as s:
            if request.entity == "product":
                t_entities = Table("products", md, autoload_with=s.bind)
            else:  # offer
                t_entities = Table("offers", md, autoload_with=s.bind)
            
            entity_exists = s.execute(
                select(t_entities.c.id).where(t_entities.c.id == request.entity_id).limit(1)
            ).first()
            
            if not entity_exists:
                raise HTTPException(
                    status_code=404,
                    detail={
                        "code": "entity_not_found",
                        "message": f"{request.entity} с ID {request.entity_id} не найден"
                    }
                )
            
            # Получаем текущие изображения
            current_images = s.execute(
                select(t_entities.c.images).where(t_entities.c.id == request.entity_id).with_for_update()
            ).first()
            
            images = []
            if current_images and current_images[0]:
                try:
                    images = json.loads(current_images[0]) if isinstance(current_images[0], str) else current_images[0]
                except (json.JSONDecodeError, TypeError):
                    images = []
            
            if not isinstance(images, list):
                images = []
            
            # Удаляем URL из списка
            if request.url in images:
                images.remove(request.url)
                
                # Обновляем сущность
                s.execute(
                    update(t_entities)
                    .where(t_entities.c.id == request.entity_id)
                    .values(images=images if request.entity == "offer" else json.dumps(images))
                )
            
                if object_key is not None:
                    get_media_client().delete_object(object_key)

    except HTTPException:
        raise
    except Exception as e:
        raise HTTPException(
            status_code=500,
            detail={
                "code": "media_service_error",
                "message": f"Ошибка медиа сервиса: {str(e)}"
            }
        )
