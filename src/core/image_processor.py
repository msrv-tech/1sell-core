"""Модуль для работы с изображениями и генерации превью"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from PIL import Image, ImageOps
import io

logger = logging.getLogger(__name__)


class ImageProcessor:
    """Класс для обработки изображений и генерации превью"""
    
    # Стандартные размеры превью
    THUMBNAIL_SIZES = {
        "small": (150, 150),
        "medium": (300, 300),
        "large": (600, 600),
    }
    
    # Поддерживаемые форматы
    SUPPORTED_FORMATS = {"JPEG", "PNG", "WEBP", "GIF"}
    
    def __init__(self):
        self.quality = 85  # Качество JPEG
        self.format = "JPEG"  # Формат по умолчанию
    
    def validate_image(self, image_path: Path) -> Dict[str, any]:
        """Валидирует изображение"""
        try:
            with Image.open(image_path) as img:
                return {
                    "valid": True,
                    "format": img.format,
                    "size": img.size,
                    "mode": img.mode,
                }
        except Exception as e:
            return {
                "valid": False,
                "error": str(e),
            }
    
    def generate_thumbnail(
        self, 
        image_path: Path, 
        size: Tuple[int, int], 
        output_path: Path,
        crop_to_fit: bool = True
    ) -> Dict[str, any]:
        """Генерирует превью изображения"""
        try:
            with Image.open(image_path) as img:
                # Конвертируем в RGB если нужно
                if img.mode in ("RGBA", "P"):
                    # Создаем белый фон для прозрачных изображений
                    background = Image.new("RGB", img.size, (255, 255, 255))
                    if img.mode == "P":
                        img = img.convert("RGBA")
                    background.paste(img, mask=img.split()[-1] if img.mode == "RGBA" else None)
                    img = background
                elif img.mode != "RGB":
                    img = img.convert("RGB")
                
                if crop_to_fit:
                    # Обрезаем и масштабируем для точного размера
                    img = ImageOps.fit(img, size, Image.Resampling.LANCZOS)
                else:
                    # Масштабируем с сохранением пропорций
                    img.thumbnail(size, Image.Resampling.LANCZOS)
                
                # Создаем директорию если не существует
                output_path.parent.mkdir(parents=True, exist_ok=True)
                
                # Сохраняем превью
                img.save(output_path, self.format, quality=self.quality, optimize=True)
                
                return {
                    "success": True,
                    "output_path": str(output_path),
                    "size": img.size,
                    "file_size": output_path.stat().st_size,
                }
                
        except Exception as e:
            logger.error(f"Error generating thumbnail: {e}")
            return {
                "success": False,
                "error": str(e),
            }
    
    def generate_all_thumbnails(
        self, 
        image_path: Path, 
        output_dir: Path,
        filename_prefix: str = ""
    ) -> Dict[str, any]:
        """Генерирует все размеры превью для изображения"""
        results = {}
        errors = []
        
        # Валидируем исходное изображение
        validation = self.validate_image(image_path)
        if not validation["valid"]:
            return {
                "success": False,
                "error": f"Invalid image: {validation['error']}",
            }
        
        # Генерируем превью для каждого размера
        for size_name, size in self.THUMBNAIL_SIZES.items():
            try:
                # Формируем имя файла превью
                if filename_prefix:
                    thumbnail_name = f"{filename_prefix}_{size_name}.jpg"
                else:
                    stem = image_path.stem
                    thumbnail_name = f"{stem}_{size_name}.jpg"
                
                thumbnail_path = output_dir / thumbnail_name
                
                # Генерируем превью
                result = self.generate_thumbnail(image_path, size, thumbnail_path)
                
                if result["success"]:
                    results[size_name] = {
                        "path": result["output_path"],
                        "size": result["size"],
                        "file_size": result["file_size"],
                    }
                else:
                    errors.append(f"{size_name}: {result['error']}")
                    
            except Exception as e:
                errors.append(f"{size_name}: {str(e)}")
        
        return {
            "success": len(errors) == 0,
            "thumbnails": results,
            "errors": errors,
            "original_image": {
                "path": str(image_path),
                "size": validation["size"],
                "format": validation["format"],
            },
        }
    
    def get_image_info(self, image_path: Path) -> Dict[str, any]:
        """Получает информацию об изображении"""
        try:
            with Image.open(image_path) as img:
                return {
                    "success": True,
                    "path": str(image_path),
                    "format": img.format,
                    "size": img.size,
                    "mode": img.mode,
                    "file_size": image_path.stat().st_size,
                    "has_transparency": img.mode in ("RGBA", "LA", "P"),
                }
        except Exception as e:
            return {
                "success": False,
                "error": str(e),
            }


# Глобальный экземпляр процессора
image_processor = ImageProcessor()
