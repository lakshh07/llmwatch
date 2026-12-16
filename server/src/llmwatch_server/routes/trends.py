from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from ..db import EventRow, get_session

router = APIRouter()


def _p95(values: list[float]) -> float:
    """Nearest-rank percentile; used only by SQLite's test/development fallback."""
    values.sort()
    index = max(0, ((95 * len(values) + 99) // 100) - 1)
    return values[index]


@router.get("/trends")
def get_trends(
    session: Annotated[Session, Depends(get_session)],
    start: Annotated[float, Query(alias="from")],
    end: Annotated[float, Query(alias="to")],
    interval: Literal["hour", "day"] = "hour",
    project: str | None = None,
    environment: str | None = None,
    model: str | None = None,
    status: str | None = None,
) -> list[dict]:
    bucket_seconds = 3600 if interval == "hour" else 86400
    filters = [EventRow.start_time >= start, EventRow.start_time < end]
    if project:
        filters.append(EventRow.project == project)
    if environment:
        filters.append(EventRow.environment == environment)
    if model:
        filters.append(EventRow.model == model)
    if status:
        filters.append(EventRow.status == status)

    # PostgreSQL calculates percentiles in the database. SQLite, used by our
    # tests and lightweight local development, has no percentile_cont, so use
    # a small compatible fallback instead.
    if session.get_bind().dialect.name != "postgresql":
        rows = session.execute(
            select(
                EventRow.start_time,
                EventRow.cost,
                EventRow.status,
                EventRow.latency,
            ).where(*filters)
        )
        buckets: dict[int, dict] = {}
        for row in rows:
            timestamp = int(row.start_time // bucket_seconds) * bucket_seconds
            point = buckets.setdefault(
                timestamp,
                {"events": 0, "cost": 0.0, "errors": 0, "latencies": []},
            )
            point["events"] += 1
            point["cost"] += row.cost or 0
            point["errors"] += row.status == "error"
            point["latencies"].append(row.latency)

        return [
            {
                "time": float(timestamp),
                "events": point["events"],
                "cost": float(point["cost"]),
                "error_rate": point["errors"] / point["events"],
                "avg_latency": sum(point["latencies"]) / point["events"],
                "p95_latency": _p95(point["latencies"]),
            }
            for timestamp, point in sorted(buckets.items())
        ]

    bucket = func.floor(EventRow.start_time / bucket_seconds) * bucket_seconds

    stmt = (
        select(
            bucket.label("time"),
            func.count(EventRow.id).label("events"),
            func.coalesce(func.sum(EventRow.cost), 0).label("cost"),
            func.avg(case((EventRow.status == "error", 1.0), else_=0.0)).label(
                "error_rate"
            ),
            func.avg(EventRow.latency).label("avg_latency"),
            func.percentile_cont(0.95)
            .within_group(EventRow.latency)
            .label("p95_latency"),
        )
        .where(*filters)
        .group_by(bucket)
        .order_by(bucket)
    )

    return [
        {
            "time": float(row.time),
            "events": row.events,
            "cost": float(row.cost),
            "error_rate": float(row.error_rate or 0),
            "avg_latency": float(row.avg_latency or 0),
            "p95_latency": float(row.p95_latency or 0),
        }
        for row in session.execute(stmt)
    ]
