from datetime import datetime, timezone
from typing import Any

from pydantic import ValidationError

from app.repositories.json_repository import JsonRepository, RepositoryDataError
from app.schemas.order import Order, OrderCreate, OrderStatus


class OrderDataError(RepositoryDataError):
    """Raised when the order data file is missing or malformed."""


class InvalidOrderError(ValueError):
    """Raised when order data is incomplete or its totals don't add up."""


class OrderRepository(JsonRepository):
    """Single owner of orders.json."""

    entity_name = "order"
    id_prefix = "ord"
    error_class = OrderDataError
    required_fields = ("customer_id", "restaurant_id", "items", "total")

    def create(self, order_data: dict[str, Any] | OrderCreate) -> dict[str, Any]:
        """Create an order, returning an existing order for a retried cart."""
        try:
            order = (
                order_data
                if isinstance(order_data, OrderCreate)
                else OrderCreate(**order_data)
            )
        except ValidationError as exc:
            raise InvalidOrderError(str(exc)) from exc

        if order.cart_id is not None:
            existing = self.get_by_cart_id(order.cart_id)
            if existing is not None:
                return existing

        record = {
            **order.model_dump(mode="json"),
            "status": "placed",
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        }
        return self._insert(record)

    def get_by_cart_id(self, cart_id: str) -> dict[str, Any] | None:
        for order in self._load():
            if order.get("cart_id") == cart_id:
                return order
        return None

    def get_by_customer(self, customer_id: str) -> list[dict[str, Any]]:
        orders = [o for o in self._load() if o["customer_id"] == customer_id]
        return sorted(
            orders,
            key=lambda o: (o["created_at"], o["id"]),
            reverse=True,
        )

    def get_by_restaurant(self, restaurant_id: str) -> list[dict[str, Any]]:
        """Return orders belonging to one restaurant, newest first."""
        orders = [
            order
            for order in self._load()
            if order["restaurant_id"] == restaurant_id
        ]
        return sorted(
            orders,
            key=lambda order: (order["created_at"], order["id"]),
            reverse=True,
        )

    def update_status(
        self,
        order_id: str,
        new_status: OrderStatus,
    ) -> dict[str, Any] | None:
        """Persist a status change. Transition rules belong to OrderService."""
        updated = self._update_record(order_id, {"status": new_status})
        if updated is None:
            return None

        try:
            return Order(**updated).model_dump(mode="json")
        except ValidationError as exc:
            raise OrderDataError(
                f"Updated order '{order_id}' is invalid: {exc}"
            ) from exc

    def _load(self) -> list[dict[str, Any]]:
        orders = super()._load()
        for index, order in enumerate(orders):
            try:
                Order(**order)
            except ValidationError as exc:
                raise OrderDataError(
                    f"Order at position {index} is invalid: "
                    f"{exc.errors()[0]['msg']}"
                ) from exc
        return orders
