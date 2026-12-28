from fastapi.testclient import TestClient

from ledger.app import create_app
from ledger.settlement import calculate_net_payout


def test_health() -> None:
    client = TestClient(create_app())
    resp = client.get("/health")
    assert resp.status_code == 200
    assert resp.json() == {"status": "ok"}


def test_create_and_fetch_account() -> None:
    client = TestClient(create_app())
    headers = {"x-tenant-id": "tenant-a", "x-user-id": "user-1"}
    create_resp = client.post(
        "/accounts",
        json={"id": "acc-1", "name": "Operating", "balance_cents": 50000},
        headers=headers,
    )
    assert create_resp.status_code == 200

    get_resp = client.get("/accounts/acc-1", headers=headers)
    assert get_resp.status_code == 200
    assert get_resp.json()["balance_cents"] == 50000


def test_net_payout() -> None:
    assert calculate_net_payout(10_000, fee_bps=290) == 9_710
