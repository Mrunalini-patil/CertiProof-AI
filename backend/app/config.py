import os
from pathlib import Path
from pydantic_settings import BaseSettings

BASE_DIR = Path(__file__).resolve().parent.parent.parent


class Settings(BaseSettings):
    app_name: str = "CertiProof AI"
    app_env: str = "development"
    database_url: str = f"sqlite:///{BASE_DIR / 'backend' / 'certiproof.db'}"
    auth_secret: str = "certiproof-incursion-2027-local-dev-secret-change-me"
    demo_password: str = "demo1234"
    token_ttl_hours: int = 72
    public_app_url: str = "http://localhost:5173"
    api_base_url: str = "http://localhost:8000"

    signing_keys_dir: str = str(BASE_DIR / "backend" / "keys")
    uploads_dir: str = str(BASE_DIR / "backend" / "uploads")
    active_key_id: str = "certiproof-ed25519-2027-01"

    @property
    def public_app_base_url(self) -> str:
        value = self.public_app_url.rstrip("/")
        if value.startswith(("http://", "https://")):
            return value
        return f"https://{value}"

    rings_adapter_mode: str = "demo"
    rings_api_url: str = ""
    rings_api_token: str = ""

    llm_provider: str = "fallback"
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2"
    lmstudio_base_url: str = "http://localhost:1234/v1"

    bhashini_api_url: str = ""
    bhashini_api_key: str = ""
    bhashini_user_id: str = ""

    tesseract_cmd: str = ""

    class Config:
        env_file = str(BASE_DIR / ".env")
        extra = "ignore"


settings = Settings()
os.makedirs(settings.signing_keys_dir, exist_ok=True)
os.makedirs(settings.uploads_dir, exist_ok=True)
