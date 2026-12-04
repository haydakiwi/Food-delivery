"""Order lifecycle rules and authorization-independent business operations."""

from typing import Any

from app.repositories.delivery_repository import DeliveryRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.restaurant_repository import RestaurantRepository
from app.schemas.order import Order, OrderStatus


class OrderNotFoundError(LookupError):
    """The requested order does not exist or is not accessible."""


class InvalidOrderTransitionError(ValueError):
    """The requested order status transition is not permitted."""


class OrderPermissionError(PermissionError):
    """The actor cannot manage this order."""


class OrderService:
    """Enforce order lifecycle rules before persisting status changes."""

    RESTAURANT_TRANSITIONS = {
        "placed": "accepted",
        "accepted": "preparing",
        "preparing": "ready_for_pickup",
    }

    def __init__(
        self,
        order_repository: OrderRepository,
        restaurant_repository: RestaurantRepository,
        delivery_repository: DeliveryRepository,
    ) -> None:
        self.order_repository = order_repository
        self.restaurant_repository = restaurant_repository
        self.delivery_repository = delivery_repository

    def get_order(self, order_id: str) -> Order:
        data = self.order_repository.get_by_id(order_id)
        if data is None:
            raise OrderNotFoundError(order_id)
        return Order(**data)

    def get_manageable_orders(
        self,
        status: OrderStatus | None = None,
    ) -> list[Order]:
        """Return all orders for delivery management, optionally filtered."""
        orders = self.order_repository.get_all()

        if status is not None:
            orders = [
                order for order in orders
                if order["status"] == status
            ]

        orders.sort(
            key=lambda order: (order["created_at"], order["id"]),
            reverse=True,
        )

        return [Order(**order) for order in orders]

    def cancel_order(self, order_id: str, customer_id: str) -> Order:
        """Allow a customer to cancel their own placed or accepted order."""
        data = self.order_repository.get_by_id(order_id)

        # Return the same error for unknown and other customers' orders.
        if data is None or data["customer_id"] != customer_id:
            raise OrderNotFoundError(order_id)

        if data["status"] not in {"placed", "accepted"}:
            raise InvalidOrderTransitionError(
                "Only placed or accepted orders can be cancelled"
            )

        if self.delivery_repository.get_by_order(order_id) is not None:
            raise InvalidOrderTransitionError(
                "An order with a delivery record cannot be cancelled"
            )

        updated = self.order_repository.update_status(order_id, "cancelled")
        if updated is None:
            raise OrderNotFoundError(order_id)

        return Order(**updated)

    def advance_restaurant_order(
        self,
        order_id: str,
        new_status: OrderStatus,
        actor_id: str,
        actor_role: str,
    ) -> Order:
        """Allow the owning restaurant or an admin to advance an order."""
        if new_status not in {
            "accepted",
            "preparing",
            "ready_for_pickup",
        }:
            raise InvalidOrderTransitionError(
                "Restaurant staff may only accept, prepare, or mark an order ready"
            )

        data = self.order_repository.get_by_id(order_id)
        if data is None:
            raise OrderNotFoundError(order_id)

        restaurant = self.restaurant_repository.get_by_id(
            data["restaurant_id"]
        )
        if restaurant is None:
            raise OrderNotFoundError(order_id)

        if actor_role != "admin" and restaurant.get("owner_id") != actor_id:
            raise OrderPermissionError(
                "Restaurant owners may only manage orders for their own restaurant"
            )

        expected = self.RESTAURANT_TRANSITIONS.get(data["status"])
        if expected != new_status:
            raise InvalidOrderTransitionError(
                f"Cannot transition order from '{data['status']}' to "
                f"'{new_status}'"
            )

        updated = self.order_repository.update_status(order_id, new_status)
        if updated is None:
            raise OrderNotFoundError(order_id)

        return Order(**updated)
