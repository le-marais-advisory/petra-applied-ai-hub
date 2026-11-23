"""Settings, read once from environment variables."""
from functools import lru_cache
from pathlib import Path

from pydantic_settings import BaseSettings

REPO_ROOT = Path(__file__).resolve().parent.parent


class Settings(BaseSettings):
    # ANTHROPIC_API_KEY is read by the Anthropic SDK itself. In Azure it is a Container Apps
    # secret backed by Key Vault, never a plain value.
    hub_model: str = "claude-opus-5-5"
    hub_effort: str = "low"
    hub_max_per_hour: int = 30
    hub_max_prompt_chars: int = 40_000
    # Optional. When set, a request whose x-ms-client-principal claims name a different tenant
    # is refused. The Entra app registration is single-tenant, so this is a second check.
    allowed_tenant_id: str = ""
    site_dir: Path = REPO_ROOT / "site"


@lru_cache
def get_settings() -> Settings:
    return Settings()
