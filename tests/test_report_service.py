from copy import deepcopy

from app.services.report_service import ORDER_STATUSES, ReportService


class FakeOrderReader:
    def __init__(self, orders: list[dict]) -> None:
        self.orders = orders

    def get_all(self) -> list[dict]:
        return self.orders


class FakeRestaurantReader:
    def __init__(self, restaurants: list[dict]) -> None:
        self.restaurants = {row["id"]: row for row in restaurants}

    def get_by_id(self, restaurant_id: str) -> dict | None:
        return self.restaurants.get(restaurant_id)


def _order(
    order_id: str,
    restaurant_id: str,
    status: str,
    subtotal: float,
    item_id: str,
    item_name: str,
    quantity: int,
) -> dict:
    return {
        "id": order_id,
        "restaurant_id": restaurant_id,
        "restaurant_name": f"Snapshot {restaurant_id}",
        "status": status,
        "subtotal": subtotal,
        "items": [
            {
                "menu_item_id": item_id,
                "name": item_name,
                "quantity": quantity,
            }
        ],
    }


def _service() -> tuple[ReportService, list[dict]]:
    orders = [
        _order("ord_1", "rest_b", "delivered", 20.0, "item_a", "Apple", 2),
        _order("ord_2", "rest_a", "delivered", 20.0, "item_b", "Burger", 2),
        _order("ord_3", "rest_a", "placed", 10.0, "item_b", "Burger", 1),
        _order("ord_4", "rest_a", "cancelled", 100.0, "item_a", "Apple", 50),
    ]
    restaurants = [
        {"id": "rest_a", "name": "Alpha"},
        {"id": "rest_b", "name": "Beta"},
    ]
    return (
        ReportService(FakeOrderReader(orders), FakeRestaurantReader(restaurants)),
        orders,
    )


def test_revenue_uses_delivered_subtotals_and_deterministic_ties() -> None:
    service, _ = _service()
    assert [row.model_dump() for row in service.revenue_by_restaurant()] == [
        {
            "restaurant_id": "rest_a",
            "restaurant_name": "Alpha",
            "revenue": 20.0,
            "delivered_order_count": 1,
        },
        {
            "restaurant_id": "rest_b",
            "restaurant_name": "Beta",
            "revenue": 20.0,
            "delivered_order_count": 1,
        },
    ]


def test_top_items_uses_snapshots_and_excludes_cancelled_orders() -> None:
    service, _ = _service()
    assert [row.model_dump() for row in service.top_items(limit=10)] == [
        {"menu_item_id": "item_b", "name": "Burger", "quantity": 3},
        {"menu_item_id": "item_a", "name": "Apple", "quantity": 2},
    ]


def test_top_items_honours_limit() -> None:
    service, _ = _service()
    assert len(service.top_items(limit=1)) == 1


def test_status_counts_include_zeroes() -> None:
    service, _ = _service()
    counts = {row.status: row.count for row in service.order_status_counts()}
    assert list(counts) == list(ORDER_STATUSES)
    assert counts["placed"] == 1
    assert counts["delivered"] == 2
    assert counts["cancelled"] == 1
    assert counts["ready_for_pickup"] == 0


def test_reports_are_read_only() -> None:
    service, orders = _service()
    before = deepcopy(orders)
    service.revenue_by_restaurant()
    service.top_items(limit=10)
    service.order_status_counts()
    assert orders == before


def test_empty_reports_are_valid() -> None:
    service = ReportService(FakeOrderReader([]), FakeRestaurantReader([]))
    assert service.revenue_by_restaurant() == []
    assert service.top_items(limit=10) == []
    assert all(row.count == 0 for row in service.order_status_counts())
