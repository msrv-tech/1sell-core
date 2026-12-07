import os

from fastapi import HTTPException


def demo_oauth_enabled() -> bool:
    return os.getenv("ENV") in {"dev", "test"}


def require_demo_oauth() -> None:
    if not demo_oauth_enabled():
        raise HTTPException(status_code=404, detail="Not Found")
