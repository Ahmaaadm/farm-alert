"""What the requests (and the AI's answers) must look like.

Each class lists the fields, their types and limits. When a request doesn't match,
pydantic stops it with a clear 400 error, before any route code runs.
For example a farm check must send: lat, lon, crop, irrigated (and lang, optional).
"""
from typing import Annotated, Literal, TypeVar

from flask import request
from pydantic import BaseModel, ConfigDict, Field

from backend.app.errors import BadRequest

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
    """The advice of a farm check, from the AI or from the crop rules (both must give these fields)."""
    model_config = ConfigDict(extra="forbid")
    level: Level
    summary: str = Field(min_length=1)
    why: list[str] = Field(min_length=1, max_length=3)
    evidence: str = Field(min_length=1)
    actions: list[Action] = Field(min_length=1, max_length=3)
    confidence: Literal["low", "medium", "high"]
    disclaimer: str = Field(min_length=1)


# Accounts and farms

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


T = TypeVar("T", bound=BaseModel)


def read_json(shape: type[T], hint: str = "Send a JSON body") -> T:
    """The request's JSON body, checked against one of the classes above."""
    body = request.get_json(silent=True)
    if not isinstance(body, dict):
        raise BadRequest(hint)
    return shape.model_validate(body)
