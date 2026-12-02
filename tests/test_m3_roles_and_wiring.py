import json
from collections.abc import Callable
from pathlib import Path

from fastapi.testclient import TestClient

from app.services.auth_service import verify_password


def test_seed_data_has_active_demo_account_for_every_role() -> None:
    customers = json.loads(Path("data/customers.json").read_text(encoding="utf-8"))
    active_by_role = {
        customer["role"]: customer for customer in customers if customer["is_active"]
    }
    assert set(active_by_role) >= {
        "customer",
        "restaurant_owner",
        "delivery_manager",
        "admin",
    }
    for role in (
        "customer",
        "restaurant_owner",
        "delivery_manager",
        "admin",
    ):
        assert verify_password("Password123!", active_by_role[role]["password_hash"])


def test_registration_cannot_self_assign_staff_role(
    client_factory: Callable[..., TestClient],
    restaurant_data_file: Path,
    menu_items_data_file: Path,
    tmp_path: Path,
) -> None:
    customers = tmp_path / "customers.json"
    customers.write_text(
        Path("data/customers.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )
    carts = tmp_path / "carts.json"
    carts.write_text("[]", encoding="utf-8")
    orders = tmp_path / "orders.json"
    orders.write_text("[]", encoding="utf-8")
    client = client_factory(
        restaurant_data_file,
        menu_items_data_file,
        customers,
        carts,
        orders,
    )
    response = client.post(
        "/customers/register",
        json={
            "name": "Not An Admin",
            "email": "not-admin@example.com",
            "password": "Password123!",
            "role": "admin",
        },
    )
    assert response.status_code == 201
    assert response.json()["role"] == "customer"


def test_route_service_dependency_can_be_overridden(client: TestClient) -> None:
    from app.api.dependencies.services import get_restaurant_service
    from app.schemas.restaurant import Restaurant

    class StubRestaurantService:
        def get_all_restaurants(self, **_filters) -> list[Restaurant]:
            return [
                Restaurant(
                    id="rest_override",
                    owner_id=None,
                    name="Dependency Override",
                    cuisine="Test",
                    rating=5.0,
                    delivery_time_minutes=1,
                    delivery_fee=0.0,
                    is_open=True,
                    address="Test",
                )
            ]

    client.app.dependency_overrides[get_restaurant_service] = (
        lambda: StubRestaurantService()
    )
    try:
        response = client.get("/restaurants")
        assert response.status_code == 200
        assert response.json()[0]["id"] == "rest_override"
    finally:
        client.app.dependency_overrides.pop(get_restaurant_service, None)


def test_openapi_documents_management_security_and_reports(
    client: TestClient,
) -> None:
    schema = client.get("/openapi.json").json()
    paths = schema["paths"]
    assert "HTTPBearer" in schema["components"]["securitySchemes"]

    protected = [
        paths["/restaurants"]["post"],
        paths["/restaurants/{restaurant_id}"]["patch"],
        paths["/restaurants/{restaurant_id}/menu/items"]["post"],
        paths["/restaurants/{restaurant_id}/menu/items/{item_id}"]["patch"],
        paths["/reports/revenue-by-restaurant"]["get"],
        paths["/reports/top-items"]["get"],
        paths["/reports/order-status-counts"]["get"],
    ]
    for operation in protected:
        assert operation["security"] == [{"HTTPBearer": []}]
        assert "401" in operation["responses"]
        assert "403" in operation["responses"]
