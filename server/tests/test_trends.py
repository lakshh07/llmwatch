import pytest
from conftest import make_row
from fastapi.testclient import TestClient

AUTH = {"Authorization": "Bearer test-key"}


def test_trends_groups_scoped_events_and_calculates_p95(
    client: TestClient, db_session
) -> None:
    db_session.add_all(
        [
            make_row(
                id="one",
                start_time=3601,
                cost=0.10,
                latency=100,
                project="support-bot",
                environment="prod",
            ),
            make_row(
                id="two",
                start_time=3650,
                cost=0.20,
                latency=900,
                status="error",
                project="support-bot",
                environment="prod",
            ),
            make_row(
                id="other-project",
                start_time=3650,
                cost=5.00,
                latency=5000,
                project="other",
                environment="prod",
            ),
        ]
    )
    db_session.commit()

    response = client.get(
        "/v1/trends?from=3600&to=7200&project=support-bot&environment=prod",
        headers=AUTH,
    )

    assert response.status_code == 200
    assert response.json() == [
        {
            "time": 3600.0,
            "events": 2,
            "cost": pytest.approx(0.30),
            "error_rate": 0.5,
            "avg_latency": 500.0,
            "p95_latency": 900.0,
        }
    ]


def test_trends_requires_auth(client: TestClient) -> None:
    response = client.get("/v1/trends?from=0&to=1")

    assert response.status_code == 401
