"""Pydantic models for request validation and for the AI agent's output."""
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field

Month = Annotated[str, Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$", description="YYYY-MM")]
Level = Literal["normal", "watch", "stress"]


class MapQuery(BaseModel):
    month: Month | None = None


class LatLon(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


class RecommendRequest(LatLon):
    model_config = ConfigDict(extra="forbid")
    crop: str = Field(min_length=1, max_length=40)
    irrigated: bool
    lang: Literal["en", "ar"] = "en"


class Action(BaseModel):
    model_config = ConfigDict(extra="forbid")
    action: str = Field(min_length=1)
    reason: str = Field(min_length=1)


class AgentOutput(BaseModel):
    """The recommendation schema (spec 8.3). Used for the LLM and the fallback."""
    model_config = ConfigDict(extra="forbid")
    level: Level
    summary: str = Field(min_length=1)
    why: list[str] = Field(min_length=1, max_length=3)
    evidence: str = Field(min_length=1)
    actions: list[Action] = Field(min_length=1, max_length=3)
    confidence: Literal["low", "medium", "high"]
    disclaimer: str = Field(min_length=1)


# ------------------------------------------------------------------ accounts and farms
Email = Annotated[str, Field(pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$", max_length=200)]


class RegisterRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=80)
    email: Email
    password: str = Field(min_length=8, max_length=200)


class LoginRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    email: Email
    password: str = Field(min_length=1, max_length=200)


class FarmRequest(LatLon):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=1, max_length=80)
    crop: str = Field(min_length=1, max_length=40)
    irrigated: bool = False
