"""Role and ownership matrix for restaurant/menu management."""

import pytest
from fastapi.testclient import TestClient


def _headers(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    assert response.status_code == 200
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


CREATE_RESTAURANT = {
    "name": "New Restaurant",
    "cuisine": "Fusion",
    "rating": 4.0,
    "delivery_time_minutes": 20,
    "delivery_fee": 2.0,
    "is_open": True,
    "address": "1 New Street",
}


@pytest.mark.parametrize(
    ("email", "expected"),
    [
        ("alice@example.com", 403),
        ("owner@example.com", 403),
        ("dispatch@example.com", 403),
        ("admin@example.com", 201),
    ],
)
def test_create_restaurant_role_matrix(
    client: TestClient,
    email: str,
    expected: int,
) -> None:
    response = client.post(
        "/restaurants",
        headers=_headers(client, email),
        json=CREATE_RESTAURANT,
    )
    assert response.status_code == expected


@pytest.mark.parametrize(
    ("email", "expected"),
    [
        ("alice@example.com", 403),
        ("owner@example.com", 200),
        ("dispatch@example.com", 403),
        ("admin@example.com", 200),
    ],
)
def test_update_owned_restaurant_role_matrix(
    client: TestClient,
    email: str,
    expected: int,
) -> None:
    response = client.patch(
        "/restaurants/1",
        headers=_headers(client, email),
        json={"is_open": False},
    )
    assert response.status_code == expected


@pytest.mark.parametrize(
    ("method", "path", "payload"),
    [
        ("patch", "/restaurants/1", {"is_open": False}),
        (
            "post",
            "/restaurants/1/menu/items",
            {
                "name": "Authorized Item",
                "description": "",
                "price": 4.0,
                "category": "Sides",
                "is_available": True,
            },
        ),
        (
            "patch",
            "/restaurants/1/menu/items/item_001",
            {"price": 18.0},
        ),
    ],
)
def test_management_endpoints_require_authentication(
    client: TestClient,
    method: str,
    path: str,
    payload: dict,
) -> None:
    response = client.request(method, path, json=payload)
    assert response.status_code == 401


def test_owner_cannot_manage_another_restaurant(client: TestClient) -> None:
    response = client.patch(
        "/restaurants/2",
        headers=_headers(client, "owner@example.com"),
        json={"is_open": False},
    )
    assert response.status_code == 403


def test_owner_can_manage_own_menu(client: TestClient) -> None:
    response = client.patch(
        "/restaurants/1/menu/items/item_001",
        headers=_headers(client, "owner@example.com"),
        json={"price": 18.0},
    )
    assert response.status_code == 200
    assert response.json()["price"] == 18.0


def test_admin_can_assign_valid_owner(client: TestClient) -> None:
    payload = {**CREATE_RESTAURANT, "owner_id": "cust_005"}
    response = client.post(
        "/restaurants",
        headers=_headers(client, "admin@example.com"),
        json=payload,
    )
    assert response.status_code == 201
    assert response.json()["owner_id"] == "cust_005"


def test_admin_cannot_assign_customer_as_owner(client: TestClient) -> None:
    payload = {**CREATE_RESTAURANT, "owner_id": "cust_001"}
    response = client.post(
        "/restaurants",
        headers=_headers(client, "admin@example.com"),
        json=payload,
    )
    assert response.status_code == 422


def test_public_restaurant_reads_remain_public(client: TestClient) -> None:
    assert client.get("/restaurants").status_code == 200
    assert client.get("/restaurants/1").status_code == 200
    assert client.get("/restaurants/1/menu").status_code == 200
    assert client.get("/restaurants/1/menu/items/item_001").status_code == 200


def test_owner_can_view_own_restaurant_orders(client: TestClient) -> None:
    response = client.get(
        "/restaurants/1/orders",
        headers=_headers(client, "owner@example.com"),
    )

    assert response.status_code == 200
    assert isinstance(response.json(), list)

    # Every returned order must belong to the requested restaurant.
    assert all(
        order["restaurant_id"] == "1"
        for order in response.json()
    )


def test_owner_cannot_view_another_restaurants_orders(
    client: TestClient,
) -> None:
    response = client.get(
        "/restaurants/2/orders",
        headers=_headers(client, "owner@example.com"),
    )

    assert response.status_code == 403


def test_admin_can_view_another_restaurants_orders(
    client: TestClient,
) -> None:
    response = client.get(
        "/restaurants/2/orders",
        headers=_headers(client, "admin@example.com"),
    )

    assert response.status_code == 200
    assert isinstance(response.json(), list)


def test_restaurant_orders_endpoint_requires_authentication(
    client: TestClient,
) -> None:
    response = client.get("/restaurants/1/orders")

    assert response.status_code == 401


def test_customer_cannot_view_restaurant_orders(client: TestClient) -> None:
    response = client.get(
        "/restaurants/1/orders",
        headers=_headers(client, "alice@example.com"),
    )

    assert response.status_code == 403
