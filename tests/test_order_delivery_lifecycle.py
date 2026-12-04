"""End-to-end tests for order, driver, and delivery lifecycle workflows."""

import json
from collections.abc import Callable
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def lifecycle_client(
    tmp_path: Path,
    client_factory: Callable[..., TestClient],
    restaurant_data_file: Path,
    menu_items_data_file: Path,
) -> TestClient:
    """Build an isolated client with temporary JSON storage."""

    customers = tmp_path / "customers.json"
    customers.write_text(
        Path("data/customers.json").read_text(encoding="utf-8"),
        encoding="utf-8",
    )

    carts = tmp_path / "carts.json"
    carts.write_text("[]", encoding="utf-8")

    orders = tmp_path / "orders.json"
    orders.write_text("[]", encoding="utf-8")

    drivers = tmp_path / "drivers.json"
    drivers.write_text("[]", encoding="utf-8")

    deliveries = tmp_path / "deliveries.json"
    deliveries.write_text("[]", encoding="utf-8")

    return client_factory(
        restaurant_data_file,
        menu_items_data_file,
        customers,
        carts,
        orders,
        drivers,
        deliveries,
    )


def _login(client: TestClient, email: str) -> dict[str, str]:
    response = client.post(
        "/auth/login",
        json={"email": email, "password": "Password123!"},
    )
    assert response.status_code == 200, response.text
    return {"Authorization": f"Bearer {response.json()['access_token']}"}


def _place_order(client: TestClient) -> dict:
    """Place an order as Alice using the real cart and checkout APIs."""

    customer = _login(client, "alice@example.com")

    added = client.post(
        "/carts/items",
        headers=customer,
        json={"menu_item_id": "item_001", "quantity": 1},
    )
    assert added.status_code == 200, added.text

    response = client.post("/checkout", headers=customer)
    assert response.status_code == 201, response.text

    return response.json()


def _advance_to_ready(client: TestClient, order_id: str) -> None:
    """Advance an order through the restaurant lifecycle."""

    owner = _login(client, "owner@example.com")

    for new_status in ("accepted", "preparing", "ready_for_pickup"):
        response = client.patch(
            f"/orders/{order_id}/status",
            headers=owner,
            json={"new_status": new_status},
        )
        assert response.status_code == 200, response.text
        assert response.json()["status"] == new_status


def _create_driver(client: TestClient) -> dict:
    manager = _login(client, "dispatch@example.com")

    response = client.post(
        "/drivers",
        headers=manager,
        json={
            "name": "Test Driver",
            "phone": "2505550100",
        },
    )
    assert response.status_code == 201, response.text
    return response.json()


def _create_delivery(
    client: TestClient,
    order_id: str,
) -> dict:
    manager = _login(client, "dispatch@example.com")

    response = client.post(
        "/deliveries",
        headers=manager,
        json={"order_id": order_id},
    )
    assert response.status_code == 201, response.text
    return response.json()


def test_complete_order_delivery_lifecycle(
    lifecycle_client: TestClient,
) -> None:
    """Verify the complete customer-to-delivery workflow."""

    client = lifecycle_client
    customer = _login(client, "alice@example.com")
    manager = _login(client, "dispatch@example.com")

    # 1. Customer places an order.
    order = _place_order(client)
    assert order["status"] == "placed"

    # 2. Restaurant prepares the order.
    _advance_to_ready(client, order["id"])

    # 3. Delivery manager creates a driver and delivery.
    driver = _create_driver(client)
    delivery = _create_delivery(client, order["id"])

    assert delivery["status"] == "pending_assignment"
    assert delivery["order_id"] == order["id"]

    # 4. Assign the driver.
    assignment = client.post(
        f"/deliveries/{delivery['id']}/assign",
        headers=manager,
        json={"driver_id": driver["id"]},
    )
    assert assignment.status_code == 200, assignment.text
    assert assignment.json()["status"] == "assigned"
    assert assignment.json()["driver_id"] == driver["id"]

    # 5. Dispatch: both delivery and order must advance.
    dispatched = client.post(
        f"/deliveries/{delivery['id']}/dispatch",
        headers=manager,
    )
    assert dispatched.status_code == 200, dispatched.text

    dispatched_data = dispatched.json()
    assert dispatched_data["delivery"]["status"] == "out_for_delivery"
    assert dispatched_data["order"]["status"] == "out_for_delivery"

    # 6. Complete: both records must become delivered.
    completed = client.post(
        f"/deliveries/{delivery['id']}/complete",
        headers=manager,
    )
    assert completed.status_code == 200, completed.text

    completed_data = completed.json()
    assert completed_data["delivery"]["status"] == "delivered"
    assert completed_data["order"]["status"] == "delivered"

    # 7. Customer history must reflect the final order status.
    history = client.get("/orders", headers=customer)
    assert history.status_code == 200
    assert history.json()[0]["status"] == "delivered"


def test_customer_can_cancel_own_placed_order(
    lifecycle_client: TestClient,
) -> None:
    client = lifecycle_client
    customer = _login(client, "alice@example.com")
    order = _place_order(client)

    response = client.post(
        f"/orders/{order['id']}/cancel",
        headers=customer,
    )

    assert response.status_code == 200, response.text
    assert response.json()["status"] == "cancelled"


def test_customer_can_cancel_own_accepted_order(
    lifecycle_client: TestClient,
) -> None:
    client = lifecycle_client
    customer = _login(client, "alice@example.com")
    order = _place_order(client)

    owner = _login(client, "owner@example.com")
    accepted = client.patch(
        f"/orders/{order['id']}/status",
        headers=owner,
        json={"new_status": "accepted"},
    )
    assert accepted.status_code == 200

    cancelled = client.post(
        f"/orders/{order['id']}/cancel",
        headers=customer,
    )

    assert cancelled.status_code == 200, cancelled.text
    assert cancelled.json()["status"] == "cancelled"


def test_customer_cannot_cancel_another_customers_order(
    lifecycle_client: TestClient,
) -> None:
    client = lifecycle_client
    order = _place_order(client)
    ben = _login(client, "ben@example.com")

    response = client.post(
        f"/orders/{order['id']}/cancel",
        headers=ben,
    )

    assert response.status_code == 404


def test_customer_cannot_cancel_order_after_preparation_started(
    lifecycle_client: TestClient,
) -> None:
    client = lifecycle_client
    customer = _login(client, "alice@example.com")
    order = _place_order(client)

    owner = _login(client, "owner@example.com")
    accepted = client.patch(
        f"/orders/{order['id']}/status",
        headers=owner,
        json={"new_status": "accepted"},
    )
    assert accepted.status_code == 200

    preparing = client.patch(
        f"/orders/{order['id']}/status",
        headers=owner,
        json={"new_status": "preparing"},
    )
    assert preparing.status_code == 200

    response = client.post(
        f"/orders/{order['id']}/cancel",
        headers=customer,
    )

    assert response.status_code == 409


def test_restaurant_owner_cannot_skip_order_status(
    lifecycle_client: TestClient,
) -> None:
    client = lifecycle_client
    order = _place_order(client)
    owner = _login(client, "owner@example.com")

    response = client.patch(
        f"/orders/{order['id']}/status",
        headers=owner,
        json={"new_status": "ready_for_pickup"},
    )

    assert response.status_code == 409


def test_customer_and_restaurant_owner_cannot_manage_deliveries(
    lifecycle_client: TestClient,
) -> None:
    client = lifecycle_client

    for email in ("alice@example.com", "owner@example.com"):
        headers = _login(client, email)

        deliveries = client.get("/deliveries", headers=headers)
        drivers = client.get("/drivers", headers=headers)

        assert deliveries.status_code == 403
        assert drivers.status_code == 403


def test_delivery_manager_can_manage_drivers(
    lifecycle_client: TestClient,
) -> None:
    client = lifecycle_client
    manager = _login(client, "dispatch@example.com")

    created = client.post(
        "/drivers",
        headers=manager,
        json={"name": "Available Driver", "phone": "2505550101"},
    )
    assert created.status_code == 201

    listed = client.get("/drivers", headers=manager)
    assert listed.status_code == 200
    assert any(
        driver["id"] == created.json()["id"]
        for driver in listed.json()
    )


def test_delivery_cannot_be_created_before_order_is_ready(
    lifecycle_client: TestClient,
) -> None:
    client = lifecycle_client
    manager = _login(client, "dispatch@example.com")
    order = _place_order(client)

    response = client.post(
        "/deliveries",
        headers=manager,
        json={"order_id": order["id"]},
    )

    assert response.status_code == 409


def test_duplicate_delivery_is_rejected(
    lifecycle_client: TestClient,
) -> None:
    client = lifecycle_client
    manager = _login(client, "dispatch@example.com")
    order = _place_order(client)
    _advance_to_ready(client, order["id"])

    first = client.post(
        "/deliveries",
        headers=manager,
        json={"order_id": order["id"]},
    )
    assert first.status_code == 201

    second = client.post(
        "/deliveries",
        headers=manager,
        json={"order_id": order["id"]},
    )

    assert second.status_code == 409


def test_delivery_cannot_be_dispatched_without_driver(
    lifecycle_client: TestClient,
) -> None:
    client = lifecycle_client
    manager = _login(client, "dispatch@example.com")
    order = _place_order(client)
    _advance_to_ready(client, order["id"])
    delivery = _create_delivery(client, order["id"])

    response = client.post(
        f"/deliveries/{delivery['id']}/dispatch",
        headers=manager,
    )

    assert response.status_code == 409


def test_driver_cannot_be_assigned_to_two_active_deliveries(
    lifecycle_client: TestClient,
) -> None:
    client = lifecycle_client
    manager = _login(client, "dispatch@example.com")

    first_order = _place_order(client)
    _advance_to_ready(client, first_order["id"])
    first_delivery = _create_delivery(client, first_order["id"])

    second_order = _place_order(client)
    _advance_to_ready(client, second_order["id"])
    second_delivery = _create_delivery(client, second_order["id"])

    driver = _create_driver(client)

    first_assignment = client.post(
        f"/deliveries/{first_delivery['id']}/assign",
        headers=manager,
        json={"driver_id": driver["id"]},
    )
    assert first_assignment.status_code == 200

    second_assignment = client.post(
        f"/deliveries/{second_delivery['id']}/assign",
        headers=manager,
        json={"driver_id": driver["id"]},
    )

    assert second_assignment.status_code == 409


def test_inactive_driver_cannot_be_assigned(
    lifecycle_client: TestClient,
) -> None:
    client = lifecycle_client
    manager = _login(client, "dispatch@example.com")

    order = _place_order(client)
    _advance_to_ready(client, order["id"])
    delivery = _create_delivery(client, order["id"])
    driver = _create_driver(client)

    deactivated = client.patch(
        f"/drivers/{driver['id']}",
        headers=manager,
        json={"is_active": False},
    )
    assert deactivated.status_code == 200

    assignment = client.post(
        f"/deliveries/{delivery['id']}/assign",
        headers=manager,
        json={"driver_id": driver["id"]},
    )

    assert assignment.status_code == 409


def test_driver_with_active_delivery_cannot_be_deactivated(
    lifecycle_client: TestClient,
) -> None:
    client = lifecycle_client
    manager = _login(client, "dispatch@example.com")

    order = _place_order(client)
    _advance_to_ready(client, order["id"])
    delivery = _create_delivery(client, order["id"])
    driver = _create_driver(client)

    assignment = client.post(
        f"/deliveries/{delivery['id']}/assign",
        headers=manager,
        json={"driver_id": driver["id"]},
    )
    assert assignment.status_code == 200

    response = client.patch(
        f"/drivers/{driver['id']}",
        headers=manager,
        json={"is_active": False},
    )

    assert response.status_code == 409


def test_delivery_and_order_records_are_persisted(
    lifecycle_client: TestClient,
    tmp_path: Path,
) -> None:
    """Check that the workflow writes both JSON records."""

    client = lifecycle_client
    manager = _login(client, "dispatch@example.com")

    order = _place_order(client)
    _advance_to_ready(client, order["id"])
    delivery = _create_delivery(client, order["id"])

    # The fixture creates these files in tmp_path.
    orders = json.loads((tmp_path / "orders.json").read_text(encoding="utf-8"))
    deliveries = json.loads(
        (tmp_path / "deliveries.json").read_text(encoding="utf-8")
    )

    assert any(item["id"] == order["id"] for item in orders)
    assert any(item["id"] == delivery["id"] for item in deliveries)


def _prepare_assigned_delivery(client: TestClient) -> tuple[dict, dict]:
    """Create a ready order, driver, and assigned delivery."""

    manager = _login(client, "dispatch@example.com")
    order = _place_order(client)
    _advance_to_ready(client, order["id"])

    driver = _create_driver(client)
    delivery = _create_delivery(client, order["id"])

    assignment = client.post(
        f"/deliveries/{delivery['id']}/assign",
        headers=manager,
        json={"driver_id": driver["id"]},
    )
    assert assignment.status_code == 200, assignment.text

    return order, delivery


def test_dispatch_failure_rolls_back_delivery(
    lifecycle_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A failed order update must restore the delivery to assigned."""

    from app.api.dependencies.services import get_delivery_service

    client = lifecycle_client
    manager = _login(client, "dispatch@example.com")
    order, delivery = _prepare_assigned_delivery(client)

    service = get_delivery_service()

    def fail_order_update(order_id: str, new_status: str):
        raise RuntimeError("Simulated order JSON write failure")

    monkeypatch.setattr(
        service.order_repository,
        "update_status",
        fail_order_update,
    )

    response = client.post(
        f"/deliveries/{delivery['id']}/dispatch",
        headers=manager,
    )

    assert response.status_code == 409

    saved_delivery = service.delivery_repository.get_by_id(delivery["id"])
    saved_order = service.order_repository.get_by_id(order["id"])

    assert saved_delivery["status"] == "assigned"
    assert saved_order["status"] == "ready_for_pickup"


def test_completion_failure_rolls_back_delivery(
    lifecycle_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A failed order completion must restore the delivery to out_for_delivery."""

    from app.api.dependencies.services import get_delivery_service

    client = lifecycle_client
    manager = _login(client, "dispatch@example.com")
    order, delivery = _prepare_assigned_delivery(client)

    service = get_delivery_service()

    dispatched = client.post(
        f"/deliveries/{delivery['id']}/dispatch",
        headers=manager,
    )
    assert dispatched.status_code == 200

    def fail_order_update(order_id: str, new_status: str):
        raise RuntimeError("Simulated order JSON write failure")

    monkeypatch.setattr(
        service.order_repository,
        "update_status",
        fail_order_update,
    )

    response = client.post(
        f"/deliveries/{delivery['id']}/complete",
        headers=manager,
    )

    assert response.status_code == 409

    saved_delivery = service.delivery_repository.get_by_id(delivery["id"])
    saved_order = service.order_repository.get_by_id(order["id"])

    assert saved_delivery["status"] == "out_for_delivery"
    assert saved_order["status"] == "out_for_delivery"


def test_failed_delivery_rollback_returns_consistency_error(
    lifecycle_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Report an internal error if both the order write and rollback fail."""

    from app.api.dependencies.services import get_delivery_service

    client = lifecycle_client
    manager = _login(client, "dispatch@example.com")
    order, delivery = _prepare_assigned_delivery(client)

    service = get_delivery_service()
    original_update = service.delivery_repository.update_status
    update_calls = 0

    def fail_rollback(
        delivery_id: str,
        new_status: str,
        **changes,
    ):
        nonlocal update_calls
        update_calls += 1

        # Allow the initial dispatch write, but fail the compensating write.
        if update_calls == 2:
            raise RuntimeError("Simulated delivery rollback failure")

        return original_update(delivery_id, new_status, **changes)

    def fail_order_update(order_id: str, new_status: str):
        raise RuntimeError("Simulated order JSON write failure")

    monkeypatch.setattr(
        service.delivery_repository,
        "update_status",
        fail_rollback,
    )
    monkeypatch.setattr(
        service.order_repository,
        "update_status",
        fail_order_update,
    )

    response = client.post(
        f"/deliveries/{delivery['id']}/dispatch",
        headers=manager,
    )

    assert response.status_code == 500
    assert update_calls == 2

    # The failed rollback leaves the delivery changed, so this is an
    # explicitly detected consistency failure, not a successful dispatch.
    saved_delivery = original_update(
        delivery["id"],
        "assigned",
        driver_id=None,
        assigned_at=None,
        dispatched_at=None,
        delivered_at=None,
    )
    assert saved_delivery["status"] == "assigned"

    saved_order = service.order_repository.get_by_id(order["id"])
    assert saved_order["status"] == "ready_for_pickup"


def test_delivery_manager_can_list_ready_for_pickup_orders(
    lifecycle_client: TestClient,
) -> None:
    order = _place_order(lifecycle_client)
    _advance_to_ready(lifecycle_client, order["id"])

    manager = _login(lifecycle_client, "dispatch@example.com")
    response = lifecycle_client.get(
        "/orders/manage?status=ready_for_pickup",
        headers=manager,
    )

    assert response.status_code == 200, response.text
    assert any(item["id"] == order["id"] for item in response.json())
    assert all(
        item["status"] == "ready_for_pickup"
        for item in response.json()
    )


def test_delivery_manager_order_list_filters_by_status(
    lifecycle_client: TestClient,
) -> None:
    order = _place_order(lifecycle_client)

    manager = _login(lifecycle_client, "dispatch@example.com")
    response = lifecycle_client.get(
        "/orders/manage?status=placed",
        headers=manager,
    )

    assert response.status_code == 200, response.text
    assert any(item["id"] == order["id"] for item in response.json())
    assert all(item["status"] == "placed" for item in response.json())


@pytest.mark.parametrize(
    "email",
    ["alice@example.com", "owner@example.com"],
)
def test_customer_and_restaurant_owner_cannot_list_manageable_orders(
    lifecycle_client: TestClient,
    email: str,
) -> None:
    headers = _login(lifecycle_client, email)

    response = lifecycle_client.get(
        "/orders/manage?status=ready_for_pickup",
        headers=headers,
    )

    assert response.status_code == 403


def test_admin_can_list_manageable_orders(
    lifecycle_client: TestClient,
) -> None:
    headers = _login(lifecycle_client, "admin@example.com")

    response = lifecycle_client.get(
        "/orders/manage",
        headers=headers,
    )

    assert response.status_code == 200, response.text
