from __future__ import annotations

from dataclasses import dataclass
from functools import lru_cache
from pathlib import Path
import os

from dotenv import load_dotenv

ROOT_DIR = Path(__file__).resolve().parents[1]
load_dotenv(ROOT_DIR / ".env")


def _clean(value: str | None) -> str | None:
    if value is None:
        return None
    stripped = value.strip()
    return stripped or None


@dataclass(frozen=True)
class Settings:
    root_dir: Path
    output_dir: Path
    cache_dir: Path
    data_file: Path
    gemini_api_key: str | None
    gemini_flash_model: str
    gemini_pro_model: str
    adzuna_app_id: str | None
    adzuna_app_key: str | None
    france_travail_client_id: str | None
    france_travail_client_secret: str | None


@lru_cache(maxsize=1)
def get_settings() -> Settings:
    return Settings(
        root_dir=ROOT_DIR,
        output_dir=ROOT_DIR / "outputs",
        cache_dir=ROOT_DIR / ".cache",
        data_file=ROOT_DIR / "applications.json",
        gemini_api_key=_clean(os.getenv("GEMINI_API_KEY")),
        gemini_flash_model=os.getenv("GEMINI_FLASH_MODEL", "gemini-2.5-flash"),
        gemini_pro_model=os.getenv("GEMINI_PRO_MODEL", "gemini-2.5-pro"),
        adzuna_app_id=_clean(os.getenv("ADZUNA_APP_ID")),
        adzuna_app_key=_clean(os.getenv("ADZUNA_APP_KEY")),
        france_travail_client_id=_clean(os.getenv("FRANCE_TRAVAIL_CLIENT_ID")),
        france_travail_client_secret=_clean(os.getenv("FRANCE_TRAVAIL_CLIENT_SECRET")),
    )
