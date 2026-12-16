from collections.abc import Iterator
from functools import lru_cache
from typing import Any

from sqlalchemy import JSON, Engine, ForeignKey, Index, create_engine
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import DeclarativeBase, Mapped, Session, mapped_column

from .config import get_settings


class Base(DeclarativeBase):
    pass


class EventRow(Base):
    __tablename__ = "events"
    __table_args__ = (
        Index(
            "ix_events_project_environment_start_time",
            "project",
            "environment",
            "start_time",
        ),
        Index("ix_events_model_start_time", "model", "start_time"),
    )

    id: Mapped[str] = mapped_column(primary_key=True)
    type: Mapped[str]
    project: Mapped[str] = mapped_column(default="default", index=True)
    environment: Mapped[str] = mapped_column(default="unknown", index=True)
    tags: Mapped[dict[str, str]] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql"), default=dict
    )
    model: Mapped[str | None]
    cost: Mapped[float | None]
    input: Mapped[Any | None] = mapped_column(
        JSON().with_variant(JSONB(), "postgresql")
    )
    output: Mapped[str | None]
    start_time: Mapped[float] = mapped_column(index=True)
    end_time: Mapped[float]
    latency: Mapped[float]
    ttft: Mapped[float | None]
    status: Mapped[str]
    error: Mapped[str | None]
    parse_error: Mapped[str | None]
    input_tokens: Mapped[int | None]
    output_tokens: Mapped[int | None]


class ScoreRow(Base):
    __tablename__ = "scores"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    event_id: Mapped[str] = mapped_column(ForeignKey("events.id"), index=True)
    name: Mapped[str]
    value: Mapped[float]
    source: Mapped[str]
    comment: Mapped[str | None]
    created_at: Mapped[float] = mapped_column(index=True)


class AlertRuleRow(Base):
    __tablename__ = "alert_rules"

    id: Mapped[int] = mapped_column(primary_key=True, autoincrement=True)
    name: Mapped[str]
    metric: Mapped[str]
    op: Mapped[str]
    threshold: Mapped[float]
    window_minutes: Mapped[int]
    score_name: Mapped[str | None]
    webhook_url: Mapped[str | None]
    enabled: Mapped[bool] = mapped_column(default=True)
    created_at: Mapped[float]
    # Written by the alerter on every check:
    firing: Mapped[bool] = mapped_column(default=False)
    last_value: Mapped[float | None]
    last_checked_at: Mapped[float | None]
    last_fired_at: Mapped[float | None]


@lru_cache
def get_engine() -> Engine:
    settings = get_settings()
    return create_engine(settings.database_url)


def get_session() -> Iterator[Session]:
    with Session(get_engine()) as session:
        yield session
