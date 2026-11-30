"""Back-end settings, read once from the environment (.env at the repo root)."""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parents[2]
load_dotenv(ROOT / ".env")


def _path(value: str) -> Path:
    p = Path(value)
    return p if p.is_absolute() else (ROOT / p).resolve()


@dataclass(frozen=True)
class Settings:
    database_url: str
    llm_provider: str                    # "openai" (default) or "anthropic"
    llm_model: str | None                # None = the provider's default model
    openai_api_key: str | None
    anthropic_api_key: str | None
    cors_origins: list[str]
    artifacts_dir: Path
    districts_geojson: Path
    secret_key: str = ""                 # signs login tokens (SECRET_KEY in .env)
    llm_timeout_s: float = 20.0          # per LLM call (spec 8.4)
    border_tolerance_km: float = 2.0     # some monitored points lie up to ~1.7 km outside the polygons
    far_point_km: float = 15.0           # distance warning threshold (spec 7)


def get_settings() -> Settings:
    url = os.getenv("DATABASE_URL")
    if not url:
        raise RuntimeError("DATABASE_URL is not set. Copy .env.example to .env and fill it in.")
    origins = os.getenv("CORS_ORIGIN", "http://localhost:5180")
    return Settings(
        database_url=url,
        llm_provider=os.getenv("LLM_PROVIDER", "openai").strip().lower(),
        llm_model=os.getenv("LLM_MODEL") or None,
        openai_api_key=os.getenv("OPENAI_API_KEY") or None,
        anthropic_api_key=os.getenv("ANTHROPIC_API_KEY") or None,
        cors_origins=[o.strip() for o in origins.split(",") if o.strip()],
        artifacts_dir=_path(os.getenv("ARTIFACTS_DIR", "./artifacts")),
        districts_geojson=_path(os.getenv("DISTRICTS_GEOJSON", "./data/raw/lbn_admbnda_adm2_cdr_20241113.json")),
        secret_key=os.getenv("SECRET_KEY", ""),
    )
