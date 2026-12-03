from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from app.services.report_service import ReportService


@pytest.fixture
def reports_client(
    client_factory: Callable[..., TestClient],
    restaurant_data_file: Path,
    menu_items_data_file: Path,
    tmp_path: Path,
) -> TestClient:
    customers = tmp_path / "customers.json"
    customers.write_text(
        Path("data/customers.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    orders = tmp_path / "orders.json"
    orders.write_text(
        Path("data/orders.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    carts = tmp_path / "carts.json"
    carts.write_text("[]", encoding="utf-8")
    return client_factory(
        restaurant_data_file,
        menu_items_data_file,
        customers,
        carts,
        orders,
    )


def _headers(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


@pytest.mark.parametrize(
    ("email", "expected"),
    [
        ("alice@example.com", 403),
        ("owner@example.com", 403),
        ("dispatch@example.com", 403),
        ("admin@example.com", 200),
    ],
)
@pytest.mark.parametrize(
    "path",
    [
        "/reports/revenue-by-restaurant",
        "/reports/top-items",
        "/reports/order-status-counts",
    ],
)
def test_reports_role_matrix(
    reports_client: TestClient,
    email: str,
    expected: int,
    path: str,
) -> None:
    response = reports_client.get(path, headers=_headers(reports_client, email))
    assert response.status_code == expected


@pytest.mark.parametrize(
    "path",
    [
        "/reports/revenue-by-restaurant",
        "/reports/top-items",
        "/reports/order-status-counts",
    ],
)
def test_reports_require_authentication(
    reports_client: TestClient,
    path: str,
) -> None:
    assert reports_client.get(path).status_code == 401


def test_report_endpoints_return_expected_shapes(
    reports_client: TestClient,
) -> None:
    headers = _headers(reports_client, "admin@example.com")
    assert (
        reports_client.get("/reports/revenue-by-restaurant", headers=headers).json()
        == []
    )
    assert (
        reports_client.get("/reports/top-items", headers=headers).json()[0][
            "menu_item_id"
        ]
        == "item_004"
    )
    counts = reports_client.get("/reports/order-status-counts", headers=headers).json()
    assert next(row for row in counts if row["status"] == "placed")["count"] == 1
    assert next(row for row in counts if row["status"] == "delivered")["count"] == 0


def test_top_items_limit_is_validated(reports_client: TestClient) -> None:
    response = reports_client.get(
        "/reports/top-items?limit=0",
        headers=_headers(reports_client, "admin@example.com"),
    )
    assert response.status_code == 422


def test_admin_report_flow_uses_order_snapshots(
    reports_client: TestClient,
) -> None:
    from app.api.dependencies.services import get_report_service

    class StaticOrders:
        def get_all(self) -> list[dict]:
            return [
                {
                    "restaurant_id": "1",
                    "restaurant_name": "Old Name",
                    "status": "delivered",
                    "subtotal": 25.0,
                    "items": [
                        {
                            "menu_item_id": "item_snapshot",
                            "name": "Historic Item",
                            "quantity": 3,
                        }
                    ],
                },
                {
                    "restaurant_id": "1",
                    "restaurant_name": "Old Name",
                    "status": "cancelled",
                    "subtotal": 100.0,
                    "items": [
                        {
                            "menu_item_id": "item_cancelled",
                            "name": "Cancelled Item",
                            "quantity": 50,
                        }
                    ],
                },
            ]

    class StaticRestaurants:
        def get_by_id(self, restaurant_id: str) -> dict | None:
            return {"id": restaurant_id, "name": "Coastal Curry"}

    reports_client.app.dependency_overrides[get_report_service] = lambda: (
        ReportService(StaticOrders(), StaticRestaurants())
    )
    try:
        headers = _headers(reports_client, "admin@example.com")
        revenue = reports_client.get("/reports/revenue-by-restaurant", headers=headers)
        top_items = reports_client.get("/reports/top-items", headers=headers)
    finally:
        reports_client.app.dependency_overrides.pop(get_report_service, None)

    assert revenue.status_code == 200
    assert revenue.json() == [
        {
            "restaurant_id": "1",
            "restaurant_name": "Coastal Curry",
            "revenue": 25.0,
            "delivered_order_count": 1,
        }
    ]
    assert top_items.status_code == 200
    assert top_items.json() == [
        {
            "menu_item_id": "item_snapshot",
            "name": "Historic Item",
            "quantity": 3,
        }
    ]
