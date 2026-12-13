"""All the back end's settings, in one place.

They are read from the .env file at the top of the project (copy .env.example to make one).
The rest of the code never reads .env itself: it gets these settings from here.
"""
import os
from dataclasses import dataclass
from pathlib import Path

from dotenv import load_dotenv

PROJECT_FOLDER = Path(__file__).resolve().parents[2]
load_dotenv(PROJECT_FOLDER / ".env")


def _project_path(value: str) -> Path:
    """A path from .env; relative paths start at the project folder."""
    path = Path(value)
    return path if path.is_absolute() else (PROJECT_FOLDER / path).resolve()


@dataclass(frozen=True)
class Settings:
    # database
    database_url: str                    # e.g. postgresql+psycopg://user:password@localhost:5432/drought

    # AI (see services/ai/provider.py)
    llm_provider: str                    # "openai" (also works with Gemini) or "anthropic"
    llm_model: str | None                # None = the provider's default model
    openai_api_key: str | None
    anthropic_api_key: str | None
    openai_base_url: str | None = None   # None = OpenAI itself; Gemini's address to use Gemini instead
    llm_timeout_s: float = 20.0          # we wait at most this long for one AI answer

    # security
    secret_key: str = ""                 # signs the login tokens
    cors_origins: tuple[str, ...] = ("http://localhost:5180",)   # websites allowed to call the API

    # data files
    districts_geojson: Path = PROJECT_FOLDER / "data/raw/lbn_admbnda_adm2_cdr_20241113.json"

    # farm checks
    border_tolerance_km: float = 2.0     # a few monitored points are up to ~1.7 km outside the border lines
    far_point_km: float = 15.0           # warn when the nearest monitored point is further than this


def get_settings() -> Settings:
    """Read the settings from .env (or the real environment)."""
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
        openai_base_url=os.getenv("OPENAI_BASE_URL") or None,
        secret_key=os.getenv("SECRET_KEY", ""),
        cors_origins=tuple(o.strip() for o in origins.split(",") if o.strip()),
        districts_geojson=_project_path(os.getenv("DISTRICTS_GEOJSON",
                                                  "./data/raw/lbn_admbnda_adm2_cdr_20241113.json")),
    )
