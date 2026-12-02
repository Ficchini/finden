from __future__ import annotations

from pydantic_settings import BaseSettings, SettingsConfigDict


_DEFAULT_DEV_JWT_SECRET = "dev-secret-change-in-production"


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    env: str = "dev"
    database_url: str = "sqlite:///./findenhub_dev.db"
    jwt_secret: str = _DEFAULT_DEV_JWT_SECRET
    jwt_expire_minutes: int = 10_080  # 7 dias
    cookie_secure: bool = False
    storage_backend: str = "local"
    local_upload_dir: str = "./uploads"
    max_upload_bytes: int = 5 * 1024 * 1024  # 5 MB
    max_vendor_photos: int = 10

    def assert_production_safe(self) -> None:
        if self.env != "dev":
            if self.jwt_secret == _DEFAULT_DEV_JWT_SECRET or len(self.jwt_secret) < 32:
                raise RuntimeError("JWT_SECRET inseguro ou padrão detectado fora de dev.")
            if not self.cookie_secure:
                raise RuntimeError("COOKIE_SECURE deve ser True fora de dev.")


settings = Settings()
settings.assert_production_safe()
