"""Application configuration using environment-aware relative paths."""

from __future__ import annotations

import os
from pathlib import Path
from typing import List

from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    """Runtime settings for VizExpert API and CV storage."""

    app_name: str = "VizExpert Inspection API"
    app_version: str = "1.0.0"
    vizexpert_env: str = os.getenv("VIZEXPERT_ENV", "development")
    public_demo_mode: bool = os.getenv("PUBLIC_DEMO_MODE", "false").lower() == "true"
    ephemeral_storage: bool = os.getenv("EPHEMERAL_STORAGE", "false").lower() == "true"
    cors_origins_raw: str = os.getenv(
        "CORS_ORIGINS",
        "http://localhost:5173,http://127.0.0.1:5173,http://localhost:4173,http://127.0.0.1:4173",
    )

    project_root: Path = Path(__file__).resolve().parents[3]
    max_upload_size_bytes: int = int(os.getenv("MAX_UPLOAD_SIZE_BYTES", str(80 * 1024 * 1024)))
    max_image_pixels: int = int(os.getenv("MAX_IMAGE_PIXELS", "25000000"))
    max_inspections_per_minute: int = int(os.getenv("MAX_INSPECTIONS_PER_MINUTE", "20"))
    cv_workers: int = int(os.getenv("CV_WORKERS", "1" if os.getenv("PUBLIC_DEMO_MODE", "false").lower() == "true" else "2"))

    @property
    def cors_origins(self) -> List[str]:
        origins = [o.strip().rstrip("/") for o in self.cors_origins_raw.split(",") if o.strip()]
        return origins or ["http://localhost:5173"]

    @property
    def data_dir(self) -> Path:
        override = os.getenv("VIZEXPERT_DATA_DIR")
        return Path(override) if override else (self.project_root / "data")

    @property
    def storage_dir(self) -> Path:
        override = os.getenv("VIZEXPERT_STORAGE_DIR")
        return Path(override) if override else (self.project_root / "storage")

    @property
    def uploads_dir(self) -> Path:
        return self.storage_dir / "uploads"

    @property
    def outputs_dir(self) -> Path:
        override = os.getenv("VIZEXPERT_OUTPUTS_DIR")
        return Path(override) if override else (self.project_root / "outputs")

    @property
    def database_url(self) -> str:
        override = os.getenv("DATABASE_URL")
        if override:
            if override.startswith("postgres://"):
                return override.replace("postgres://", "postgresql+psycopg2://", 1)
            return override
        db_path = self.storage_dir / "vizexpert.db"
        return f"sqlite:///{db_path.as_posix()}"

    @property
    def storage_backend(self) -> str:
        return "postgresql" if self.database_url.startswith("postgresql") else "sqlite"


settings = Settings()

for _dir in (settings.storage_dir, settings.uploads_dir, settings.outputs_dir):
    _dir.mkdir(parents=True, exist_ok=True)
