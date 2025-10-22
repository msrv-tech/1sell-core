"""
Утилиты для работы с кириллицей и slug
"""

import re
import unicodedata
from typing import Dict, Any


def normalize_slug(text: str) -> str:
    """
    Нормализует текст в slug для использования в URL и фильтрах

    Args:
        text: Исходный текст (может содержать кириллицу)

    Returns:
        Нормализованный slug в ASCII

    Examples:
        normalize_slug("Чёрный") -> "chernyi"
        normalize_slug("Тёмно-синий") -> "temno-sinii"
        normalize_slug("KidsComfort") -> "kidscomfort"
    """
    if not text:
        return ""

    # Кириллица в транслитерацию
    cyrillic_map = {
        "а": "a",
        "б": "b",
        "в": "v",
        "г": "g",
        "д": "d",
        "е": "e",
        "ё": "yo",
        "ж": "zh",
        "з": "z",
        "и": "i",
        "й": "y",
        "к": "k",
        "л": "l",
        "м": "m",
        "н": "n",
        "о": "o",
        "п": "p",
        "р": "r",
        "с": "s",
        "т": "t",
        "у": "u",
        "ф": "f",
        "х": "h",
        "ц": "ts",
        "ч": "ch",
        "ш": "sh",
        "щ": "sch",
        "ъ": "",
        "ы": "y",
        "ь": "",
        "э": "e",
        "ю": "yu",
        "я": "ya",
        "А": "A",
        "Б": "B",
        "В": "V",
        "Г": "G",
        "Д": "D",
        "Е": "E",
        "Ё": "Yo",
        "Ж": "Zh",
        "З": "Z",
        "И": "I",
        "Й": "Y",
        "К": "K",
        "Л": "L",
        "М": "M",
        "Н": "N",
        "О": "O",
        "П": "P",
        "Р": "R",
        "С": "S",
        "Т": "T",
        "У": "U",
        "Ф": "F",
        "Х": "H",
        "Ц": "Ts",
        "Ч": "Ch",
        "Ш": "Sh",
        "Щ": "Sch",
        "Ъ": "",
        "Ы": "Y",
        "Ь": "",
        "Э": "E",
        "Ю": "Yu",
        "Я": "Ya",
    }

    # Заменяем кириллицу
    result = ""
    for char in text:
        if char in cyrillic_map:
            result += cyrillic_map[char]
        else:
            result += char

    # Нормализуем Unicode (NFC)
    result = unicodedata.normalize("NFC", result)

    # Убираем акценты и диакритические знаки
    result = unicodedata.normalize("NFD", result)
    result = "".join(c for c in result if unicodedata.category(c) != "Mn")

    # Приводим к нижнему регистру
    result = result.lower()

    # Заменяем пробелы и специальные символы на дефисы
    result = re.sub(r"[^\w\-]", "-", result)

    # Убираем множественные дефисы
    result = re.sub(r"-+", "-", result)

    # Убираем дефисы в начале и конце
    result = result.strip("-")

    return result


def create_canonical_attribute(value: str, label_ru: str = None) -> Dict[str, Any]:
    """
    Создает канонический атрибут со slug и label_ru

    Args:
        value: Исходное значение атрибута
        label_ru: Русское название (если не указано, используется value)

    Returns:
        Словарь с полями value_slug и value_label_ru

    Examples:
        create_canonical_attribute("Чёрный") -> {
            "value_slug": "chernyi",
            "value_label_ru": "Чёрный"
        }
    """
    return {"value_slug": normalize_slug(value), "value_label_ru": label_ru or value}


def extract_value_from_canonical(attribute: Dict[str, Any]) -> str:
    """
    Извлекает значение из канонического атрибута для обратной совместимости

    Args:
        attribute: Канонический атрибут

    Returns:
        Значение для обратной совместимости
    """
    # Если это уже строка (старый формат), возвращаем как есть
    if isinstance(attribute, str):
        return attribute

    # Если это словарь с каноническими полями, возвращаем slug
    if isinstance(attribute, dict):
        return attribute.get("value_slug", attribute.get("value", ""))

    return str(attribute)


def get_label_ru_from_canonical(attribute: Dict[str, Any]) -> str:
    """
    Извлекает русское название из канонического атрибута

    Args:
        attribute: Канонический атрибут

    Returns:
        Русское название для отображения
    """
    # Если это строка (старый формат), возвращаем как есть
    if isinstance(attribute, str):
        return attribute

    # Если это словарь с каноническими полями, возвращаем label_ru
    if isinstance(attribute, dict):
        return attribute.get("value_label_ru", attribute.get("value", ""))

    return str(attribute)
