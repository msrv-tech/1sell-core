from __future__ import annotations

from typing import Dict


def render_signup_verification(locale: str, code: str) -> Dict[str, str]:
    if locale.lower().startswith("ru"):
        subject = "Подтверждение регистрации"
        body = f"Ваш код подтверждения: {code}"
    else:
        subject = "Confirm your registration"
        body = f"Your verification code: {code}"
    return {"subject": subject, "body": body}


