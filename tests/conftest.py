
"""Shared pytest fixtures for API tests.

The application is imported only after the test data path is configured. This
keeps tests isolated from the committed data directory.
"""

from __future__ import annotations

import importlib
import json
import sys
from collections.abc import Callable, Iterator
from pathlib import Path

import pytest
from fastapi.testclient import TestClient


@pytest.fixture
def sample_restaurants() -> list[dict[str, object]]:
    """Restaurant records that match the fields agreed on by the team."""

    return [
        {
            "id": "1",
            "owner_id": "cust_005",
            "name": "Coastal Curry",
            "cuisine": "Indian",
            "rating": 4.7,
            "delivery_time_minutes": 30,
            "delivery_fee": 3.99,
            "is_open": True,
            "address": "123 Main St",
        },
        {
            "id": "2",
            "owner_id": None,
            "name": "Maple Sushi",
            "cuisine": "Japanese",
            "rating": 4.5,
            "delivery_time_minutes": 25,
            "delivery_fee": 2.99,
            "is_open": True,
            "address": "456 Maple Ave",
        },
    ]


@pytest.fixture
def restaurant_data_file(
    tmp_path: Path, sample_restaurants: list[dict[str, object]]
) -> Path:
    """Write valid restaurant data outside the committed data directory."""

    data_file = tmp_path / "restaurants.json"
    data_file.write_text(json.dumps(sample_restaurants), encoding="utf-8")
    return data_file


@pytest.fixture
def sample_menu_items() -> list[dict[str, object]]:
    """Menu-item records linked to the temporary restaurant records."""

    return [
        {
            "id": "item_001",
            "restaurant_id": "1",
            "name": "Butter Chicken",
            "description": "Creamy tomato curry",
            "price": 16.99,
            "category": "Mains",
            "is_available": True,
        },
        {
            "id": "item_002",
            "restaurant_id": "1",
            "name": "Garlic Naan",
            "description": "Tandoor-baked flatbread",
            "price": 3.99,
            "category": "Sides",
            "is_available": True,
        },
        {
            "id": "item_003",
            "restaurant_id": "2",
            "name": "Salmon Roll",
            "description": "Salmon and avocado roll",
            "price": 11.50,
            "category": "Sushi",
            "is_available": False,
        },
    ]


@pytest.fixture
def menu_items_data_file(
    tmp_path: Path, sample_menu_items: list[dict[str, object]]
) -> Path:
    """Write valid menu data outside the committed data directory."""

    data_file = tmp_path / "menu_items.json"
    data_file.write_text(json.dumps(sample_menu_items), encoding="utf-8")
    return data_file


@pytest.fixture
def invalid_restaurant_data_file(tmp_path: Path) -> Path:
    """Create a file whose contents are deliberately not valid JSON."""

    data_file = tmp_path / "invalid-restaurants.json"
    data_file.write_text("{not valid json", encoding="utf-8")
    return data_file


@pytest.fixture
def missing_restaurant_data_file(tmp_path: Path) -> Path:
    """Return a path that is guaranteed not to exist."""

    return tmp_path / "missing-restaurants.json"


def _clear_application_modules() -> None:
    """Remove cached modules that may have captured an older data path."""

    reload_prefixes = (
        "app.api",
        "app.core.config",
        "app.main",
        "app.repositories",
        "app.services",
    )
    for module_name in list(sys.modules):
        if module_name.startswith(reload_prefixes):
            sys.modules.pop(module_name, None)


@pytest.fixture
def client_factory(
    monkeypatch: pytest.MonkeyPatch,
) -> Iterator[Callable[..., TestClient]]:
    """Build a test client configured to read from chosen data files."""

    clients: list[TestClient] = []

    def build_client(
        data_path: Path,
        menu_items_path: Path | None = None,
        customers_path: Path | None = None,
        carts_path: Path | None = None,
        orders_path: Path | None = None,
        drivers_path: Path | None = None,
        deliveries_path: Path | None = None,
    ) -> TestClient:
        # Keep new repositories isolated from committed application data.
        if drivers_path is None:
            drivers_path = data_path.parent / "drivers.json"
            if not drivers_path.exists():
                drivers_path.write_text("[]\n", encoding="utf-8")

        if deliveries_path is None:
            deliveries_path = data_path.parent / "deliveries.json"
            if not deliveries_path.exists():
                deliveries_path.write_text("[]\n", encoding="utf-8")

        monkeypatch.setenv("DATA_PATH", str(data_path))
        monkeypatch.setenv("DRIVERS_PATH", str(drivers_path))
        monkeypatch.setenv("DELIVERIES_PATH", str(deliveries_path))

        if menu_items_path is not None:
            monkeypatch.setenv("MENU_ITEMS_PATH", str(menu_items_path))

        if customers_path is not None:
            monkeypatch.setenv("CUSTOMERS_PATH", str(customers_path))

        if carts_path is not None:
            monkeypatch.setenv("CARTS_PATH", str(carts_path))

        if orders_path is not None:
            monkeypatch.setenv("ORDERS_PATH", str(orders_path))

        monkeypatch.setenv("AUTH_SECRET", "test-only-auth-secret")
        monkeypatch.setenv("AUTH_TOKEN_TTL_SECONDS", "3600")
        _clear_application_modules()

        config = importlib.import_module("app.core.config")

        monkeypatch.setattr(config, "DATA_PATH", str(data_path), raising=False)
        monkeypatch.setattr(
            config, "DRIVERS_PATH", str(drivers_path), raising=False
        )
        monkeypatch.setattr(
            config, "DELIVERIES_PATH", str(deliveries_path), raising=False
        )

        if menu_items_path is not None:
            monkeypatch.setattr(
                config, "MENU_ITEMS_PATH", str(menu_items_path), raising=False
            )

        if customers_path is not None:
            monkeypatch.setattr(
                config, "CUSTOMERS_PATH", str(customers_path), raising=False
            )

        if carts_path is not None:
            monkeypatch.setattr(
                config, "CARTS_PATH", str(carts_path), raising=False
            )

        if orders_path is not None:
            monkeypatch.setattr(
                config, "ORDERS_PATH", str(orders_path), raising=False
            )

        application = importlib.import_module("app.main").app
        client = TestClient(application, raise_server_exceptions=False)
        clients.append(client)
        return client

    yield build_client

    for client in clients:
        client.close()


@pytest.fixture
def client(
    client_factory: Callable[..., TestClient],
    restaurant_data_file: Path,
    menu_items_data_file: Path,
) -> TestClient:
    """Return a client backed by valid temporary restaurant data."""

    return client_factory(restaurant_data_file, menu_items_data_file)
