"""Create idempotent, local-only demo data for the LLMWatch dashboard."""

import argparse
import random
from time import time

from sqlalchemy import select
from sqlalchemy.orm import Session

from .db import EventRow, ScoreRow, get_engine
from .migrate import check_schema

SCOPES = [
    ("support-bot", "prod"),
    ("support-bot", "staging"),
    ("research-assistant", "prod"),
]
MODELS = ["claude-haiku-5-5", "gpt-4", "claude-sonnet-5-5"]


def build_demo_rows(days: int, events_per_hour: int) -> list[EventRow]:
    """Build deterministic events across the requested recent time window."""
    rng = random.Random(42)
    current_hour = int(time() // 3600) * 3600
    first_hour = current_hour - (days * 24 * 3600)
    rows: list[EventRow] = []

    for hour in range(first_hour, current_hour, 3600):
        for index in range(events_per_hour):
            project, environment = SCOPES[(hour // 3600 + index) % len(SCOPES)]
            model = MODELS[(hour // 3600 + index) % len(MODELS)]
            is_error = rng.random() < (0.08 if environment == "prod" else 0.03)
            latency = round(rng.uniform(250, 1800) * (3 if is_error else 1), 2)
            input_tokens = rng.randint(150, 1800)
            output_tokens = rng.randint(80, 800)
            started_at = hour + (index * (3600 / events_per_hour))

            rows.append(
                EventRow(
                    id=f"demo-{hour}-{index}",
                    type="generation",
                    project=project,
                    environment=environment,
                    tags={
                        "seed": "demo",
                        "endpoint": "answer-question",
                        "prompt_version": "v3",
                    },
                    model=model,
                    cost=round((input_tokens + output_tokens) * 0.000002, 6),
                    input={"messages": [{"role": "user", "content": "Demo question"}]},
                    output=None if is_error else "This is a demo LLM response.",
                    start_time=started_at,
                    end_time=started_at + (latency / 1000),
                    latency=latency,
                    ttft=round(latency * rng.uniform(0.1, 0.35), 2),
                    status="error" if is_error else "ok",
                    error="Demo upstream timeout" if is_error else None,
                    parse_error=None,
                    input_tokens=input_tokens,
                    output_tokens=output_tokens,
                )
            )

    return rows


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed local LLMWatch demo data")
    parser.add_argument("--days", type=int, default=7)
    parser.add_argument("--events-per-hour", type=int, default=4)
    args = parser.parse_args()
    if args.days < 1 or args.events_per_hour < 1:
        parser.error("--days and --events-per-hour must both be at least 1")

    check_schema()
    rows = build_demo_rows(args.days, args.events_per_hour)
    with Session(get_engine()) as session:
        existing_ids = set(
            session.scalars(
                select(EventRow.id).where(EventRow.id.in_(row.id for row in rows))
            )
        )
        new_rows = [row for row in rows if row.id not in existing_ids]
        session.add_all(new_rows)
        session.add_all(
            ScoreRow(
                event_id=row.id,
                name="helpfulness",
                value=0.0 if row.status == "error" else 1.0,
                source="heuristic",
                comment="Generated demo score",
                created_at=row.end_time,
            )
            for row in new_rows
        )
        session.commit()

    print(
        f"Seeded {len(new_rows)} demo events ({len(rows) - len(new_rows)} already existed)."
    )


if __name__ == "__main__":
    main()
