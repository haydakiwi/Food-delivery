"""Read-only reporting built from immutable order snapshots."""

from collections.abc import Iterable
from typing import Any, Protocol

from app.schemas.report import OrderStatusCount, RestaurantRevenue, TopMenuItem


ORDER_STATUSES = (
    "placed",
    "accepted",
    "preparing",
    "ready_for_pickup",
    "out_for_delivery",
    "delivered",
    "cancelled",
)


class OrderReader(Protocol):
    def get_all(self) -> list[dict[str, Any]]: ...


class RestaurantReader(Protocol):
    def get_by_id(self, restaurant_id: str) -> dict[str, Any] | None: ...


class ReportService:
    """Calculate deterministic reports without mutating persistent records."""

    def __init__(
        self,
        order_repository: OrderReader,
        restaurant_repository: RestaurantReader,
    ) -> None:
        self.order_repository = order_repository
        self.restaurant_repository = restaurant_repository

    def revenue_by_restaurant(self) -> list[RestaurantRevenue]:
        """Return delivered-order subtotal by restaurant.

        Delivery fees are excluded because they are not restaurant revenue.
        Ties are ordered by restaurant name, then stable restaurant ID.
        """
        totals: dict[str, dict[str, Any]] = {}

        for order in self.order_repository.get_all():
            if order.get("status") != "delivered":
                continue

            restaurant_id = str(order["restaurant_id"])
            current = self.restaurant_repository.get_by_id(restaurant_id)
            restaurant_name = (
                str(current["name"])
                if current is not None
                else str(order["restaurant_name"])
            )
            group = totals.setdefault(
                restaurant_id,
                {
                    "restaurant_id": restaurant_id,
                    "restaurant_name": restaurant_name,
                    "revenue": 0.0,
                    "delivered_order_count": 0,
                },
            )
            group["restaurant_name"] = restaurant_name
            group["revenue"] = round(
                float(group["revenue"]) + float(order["subtotal"]), 2
            )
            group["delivered_order_count"] += 1

        rows = [RestaurantRevenue(**group) for group in totals.values()]
        return sorted(
            rows,
            key=lambda row: (
                -row.revenue,
                row.restaurant_name.casefold(),
                row.restaurant_id,
            ),
        )

    def top_items(self, limit: int) -> list[TopMenuItem]:
        """Rank item snapshots by quantity across non-cancelled orders."""
        totals: dict[str, dict[str, Any]] = {}

        for order in self.order_repository.get_all():
            if order.get("status") == "cancelled":
                continue
            for item in self._items(order):
                item_id = str(item["menu_item_id"])
                group = totals.setdefault(
                    item_id,
                    {
                        "menu_item_id": item_id,
                        "name": str(item["name"]),
                        "quantity": 0,
                    },
                )
                group["quantity"] += int(item["quantity"])

        rows = [TopMenuItem(**group) for group in totals.values()]
        rows.sort(
            key=lambda row: (
                -row.quantity,
                row.name.casefold(),
                row.menu_item_id,
            )
        )
        return rows[:limit]

    def order_status_counts(self) -> list[OrderStatusCount]:
        """Return every agreed status, including zero-count statuses."""
        counts = dict.fromkeys(ORDER_STATUSES, 0)
        for order in self.order_repository.get_all():
            status = str(order.get("status", "placed"))
            counts[status] = counts.get(status, 0) + 1

        known = [
            OrderStatusCount(status=status, count=counts.pop(status))
            for status in ORDER_STATUSES
        ]
        unknown = [
            OrderStatusCount(status=status, count=count)
            for status, count in sorted(counts.items())
        ]
        return known + unknown

    @staticmethod
    def _items(order: dict[str, Any]) -> Iterable[dict[str, Any]]:
        items = order.get("items", [])
        return items if isinstance(items, list) else []
