"""The database tables, as Python classes (SQLAlchemy models).

One class = one table, one attribute = one column. The routes use these classes
instead of writing SQL by hand, for example:
    db().scalars(select(Farm).where(Farm.user_id == 3))     all the farms of user 3
    db().add(Farm(name="Olive field", ...)); db().commit()   save a new farm

The tables are created by db/schema.sql (the data pipeline runs it). These classes must
match that file; tests/test_models.py checks that they do.

Two groups of tables:
- forecast data, written by the ML pipeline (ml/load_db.py) and only read by the website:
  District, Point, MonthlyData, Prediction, SimilarSeason, DistrictSummary, CropRule, ModelMetrics
- website data, written by the back end: User, Farm, Check, Question, and Recommendation
  (the saved AI answers, so the same farm check is never sent to the AI twice)
"""
from datetime import date, datetime

from sqlalchemy import REAL, BigInteger, DateTime, Double, ForeignKey, Text, func
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    # which database type each Python type becomes (unless a column says otherwise)
    type_annotation_map = {
        str: Text,
        float: Double,
        datetime: DateTime(timezone=True),
        dict: JSONB,
        list: JSONB,
    }


def created_now() -> Mapped[datetime]:
    """A "created_at" column, filled by the database with the current time."""
    return mapped_column(server_default=func.now())


# Forecast data (written by the ML pipeline)

class District(Base):
    """One of Lebanon's 26 districts (qadaa)."""
    __tablename__ = "districts"
    code: Mapped[str] = mapped_column(primary_key=True)       # e.g. "LB44"
    name_en: Mapped[str]
    governorate: Mapped[str | None]


class Point(Base):
    """One of the 287 monitored farmland points."""
    __tablename__ = "points"
    point_id: Mapped[str] = mapped_column(primary_key=True)   # e.g. "P253"
    name: Mapped[str]
    district_code: Mapped[str] = mapped_column(ForeignKey("districts.code"))
    lat: Mapped[float]
    lon: Mapped[float]
    assumed_main_crop: Mapped[str | None]


class MonthlyData(Base):
    """What we measured at one point in one month: greenness (NDVI), rain and temperature."""
    __tablename__ = "monthly_data"
    point_id: Mapped[str] = mapped_column(ForeignKey("points.point_id"), primary_key=True)
    month: Mapped[date] = mapped_column(primary_key=True)    # first day of the month
    ndvi: Mapped[float | None] = mapped_column(REAL)
    ndvi_interpolated: Mapped[bool | None] = mapped_column(server_default="false")   # filled-in gap
    rain_mm: Mapped[float | None] = mapped_column(REAL)
    temp_c: Mapped[float | None] = mapped_column(REAL)
    ndvi_normal: Mapped[float | None] = mapped_column(REAL)  # usual greenness for this month here
    rain_3m_anomaly: Mapped[float | None] = mapped_column(REAL)
    temp_anomaly: Mapped[float | None] = mapped_column(REAL)
    rain_normal: Mapped[float | None] = mapped_column(REAL)


class Prediction(Base):
    """The model's forecast for one point: next month's greenness and its level."""
    __tablename__ = "predictions"
    point_id: Mapped[str] = mapped_column(ForeignKey("points.point_id"), primary_key=True)
    base_month: Mapped[date]                                  # the month whose data we used
    target_month: Mapped[date] = mapped_column(primary_key=True)   # the month we forecast
    ndvi_pred: Mapped[float] = mapped_column(REAL)            # forecast greenness
    ndvi_normal: Mapped[float] = mapped_column(REAL)          # usual greenness for that month
    z_score: Mapped[float] = mapped_column(REAL)              # how unusual: (forecast - normal) / usual change
    level: Mapped[str]                                        # "normal", "watch" or "stress"
    top_drivers: Mapped[list]                                 # the reasons ("Why")
    ndvi_actual: Mapped[float | None] = mapped_column(REAL)   # filled in once the month is over
    level_actual: Mapped[str | None]
    out_of_sample: Mapped[bool]
    model_version: Mapped[str]


class SimilarSeason(Base):
    """The 5 past seasons most like this one, and what happened next (kNN)."""
    __tablename__ = "similar_seasons"
    point_id: Mapped[str] = mapped_column(ForeignKey("points.point_id"), primary_key=True)
    target_month: Mapped[date] = mapped_column(primary_key=True)
    neighbours: Mapped[list]
    stressed_count: Mapped[int]
    watch_or_stress_count: Mapped[int]


class DistrictSummary(Base):
    """One district in one month: how many of its points are normal / watch / stress."""
    __tablename__ = "district_summary"
    district_code: Mapped[str] = mapped_column(ForeignKey("districts.code"), primary_key=True)
    target_month: Mapped[date] = mapped_column(primary_key=True)
    n_points: Mapped[int]
    pct_normal: Mapped[float] = mapped_column(REAL)
    pct_watch: Mapped[float] = mapped_column(REAL)
    pct_stress: Mapped[float] = mapped_column(REAL)
    level: Mapped[str]
    mean_rain_3m_anomaly: Mapped[float | None] = mapped_column(REAL)


class CropRule(Base):
    """Advice for one crop: when it's sensitive and what to do at each level."""
    __tablename__ = "crop_rules"
    crop: Mapped[str] = mapped_column(primary_key=True)
    growing_months: Mapped[str | None]
    sensitive_stage: Mapped[str | None]
    sensitive_months: Mapped[str | None]
    water_need: Mapped[str | None]
    action_if_watch: Mapped[str | None]
    action_if_stress: Mapped[str | None]
    note_if_irrigated: Mapped[str | None]


class ModelMetrics(Base):
    """How well the current model scored when it was tested."""
    __tablename__ = "model_metrics"
    model_version: Mapped[str] = mapped_column(primary_key=True)
    trained_at: Mapped[datetime]
    metrics: Mapped[dict]


# Website data (written by the back end)

class Recommendation(Base):
    """A saved farm-check advice (from the AI or the rules), reused for the same farm check."""
    __tablename__ = "recommendations"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    cache_key: Mapped[str] = mapped_column(unique=True)       # point|month|crop|irrigated|lang|model
    point_id: Mapped[str | None] = mapped_column(ForeignKey("points.point_id"))
    target_month: Mapped[date]
    crop: Mapped[str]
    irrigated: Mapped[bool]
    lang: Mapped[str]
    context: Mapped[dict]                                     # the facts we sent to the AI
    output: Mapped[dict]                                      # the advice we got back
    source: Mapped[str]                                       # "llm" (the AI) or "fallback" (the rules)
    created_at: Mapped[datetime | None] = created_now()


class User(Base):
    """An account. The password itself is never stored, only a hash of it."""
    __tablename__ = "users"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    email: Mapped[str] = mapped_column(unique=True)           # saved in lower case
    name: Mapped[str]
    password_hash: Mapped[str]
    created_at: Mapped[datetime | None] = created_now()


class Farm(Base):
    """A field saved by a user on the "My farms" page."""
    __tablename__ = "farms"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    name: Mapped[str]
    lat: Mapped[float]
    lon: Mapped[float]
    crop: Mapped[str]
    irrigated: Mapped[bool] = mapped_column(server_default="false")
    created_at: Mapped[datetime | None] = created_now()


class Check(Base):
    """One farm check, with the full answer the user saw (the "History" page)."""
    __tablename__ = "checks"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    lat: Mapped[float]
    lon: Mapped[float]
    crop: Mapped[str]
    irrigated: Mapped[bool]
    lang: Mapped[str]
    point_id: Mapped[str]
    district: Mapped[str | None]
    target_month: Mapped[date]
    level: Mapped[str]
    result: Mapped[dict]                                      # everything the page showed
    created_at: Mapped[datetime | None] = created_now()


class Question(Base):
    """A question asked on the "Get advice" page, and the AI's answer."""
    __tablename__ = "questions"
    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    user_id: Mapped[int] = mapped_column(BigInteger, ForeignKey("users.id", ondelete="CASCADE"))
    question: Mapped[str]
    qkey: Mapped[str]                                         # the question in lower case, for reuse
    lang: Mapped[str]
    on_topic: Mapped[bool]                                    # false = not about farming, no answer
    answer: Mapped[str | None]
    from_ai: Mapped[bool]                                     # false = reused a saved answer (free)
    created_at: Mapped[datetime | None] = created_now()
