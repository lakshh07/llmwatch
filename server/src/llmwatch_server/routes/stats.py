from typing import Annotated

from fastapi import APIRouter, Depends, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..db import EventRow, ScoreRow, get_session
from ..models import ModelStats, ScoreStats, StatsOut

router = APIRouter()


@router.get("/stats")
def get_stats(
    session: Annotated[Session, Depends(get_session)],
    model: str | None = None,
    status: str | None = None,
    project: str | None = None,
    environment: str | None = None,
    start: Annotated[float | None, Query(alias="from")] = None,
    end: Annotated[float | None, Query(alias="to")] = None,
) -> StatsOut:
    # Keep every number on the overview page scoped to exactly the same set
    # of events as the event table.
    filters = []
    if model is not None:
        filters.append(EventRow.model == model)
    if status is not None:
        filters.append(EventRow.status == status)
    if project is not None:
        filters.append(EventRow.project == project)
    if environment is not None:
        filters.append(EventRow.environment == environment)
    if start is not None:
        filters.append(EventRow.start_time >= start)
    if end is not None:
        filters.append(EventRow.start_time < end)

    totals_stmt = select(
        func.count(),
        func.sum(EventRow.cost),
        func.avg(EventRow.latency),
        func.count().filter(EventRow.status == "error"),
    ).where(*filters)
    total_events, total_cost, avg_latency, error_count = session.execute(
        totals_stmt
    ).one()

    by_model_stmt = (
        select(
            EventRow.model,
            func.count(),
            func.sum(EventRow.cost),
        )
        .where(*filters)
        .group_by(EventRow.model)
        .order_by(func.sum(EventRow.cost).desc())
    )
    by_model = [
        ModelStats(model=model, events=events, cost=cost or 0)
        for model, events, cost in session.execute(by_model_stmt)
    ]

    # One row per (score name, source), e.g. helpfulness/model, fast/heuristic.
    scores_stmt = (
        select(ScoreRow.name, ScoreRow.source, func.count(), func.avg(ScoreRow.value))
        .join(EventRow, EventRow.id == ScoreRow.event_id)
        .where(*filters)
        .group_by(ScoreRow.name, ScoreRow.source)
        .order_by(ScoreRow.name, ScoreRow.source)
    )
    scores = [
        ScoreStats(name=name, source=source, count=count, avg=avg)
        for name, source, count, avg in session.execute(scores_stmt)
    ]

    return StatsOut(
        total_events=total_events or 0,
        total_cost=total_cost or 0,
        avg_latency=avg_latency or 0,
        error_count=error_count or 0,
        by_model=by_model,
        scores=scores,
    )
