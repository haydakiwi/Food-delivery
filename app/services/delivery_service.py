"""Driver management and delivery lifecycle business rules."""

from datetime import datetime, timezone
from typing import Any

from app.repositories.delivery_repository import DeliveryRepository
from app.repositories.driver_repository import DriverRepository
from app.repositories.order_repository import OrderRepository
from app.schemas.delivery import Delivery
from app.schemas.driver import Driver, DriverCreate, DriverUpdate
from app.schemas.order import Order


class DeliveryNotFoundError(LookupError):
    """The requested delivery does not exist."""


class DriverNotFoundError(LookupError):
    """The requested driver does not exist."""


class InvalidDeliveryTransitionError(ValueError):
    """The requested delivery operation is not permitted."""


class DeliveryConsistencyError(RuntimeError):
    """A failed cross-file update could not be safely rolled back."""


class DeliveryService:
    """Manage drivers and keep order and delivery lifecycle states aligned."""

    def __init__(
        self,
        delivery_repository: DeliveryRepository,
        driver_repository: DriverRepository,
        order_repository: OrderRepository,
    ) -> None:
        self.delivery_repository = delivery_repository
        self.driver_repository = driver_repository
        self.order_repository = order_repository

    def get_drivers(self) -> list[Driver]:
        return [
            Driver(**driver)
            for driver in self.driver_repository.get_all()
        ]

    def create_driver(self, data: DriverCreate) -> Driver:
        return Driver(**self.driver_repository.create(data))

    def update_driver(
        self,
        driver_id: str,
        data: DriverUpdate,
    ) -> Driver:
        current = self.driver_repository.get_by_id(driver_id)
        if current is None:
            raise DriverNotFoundError(driver_id)

        changes = data.model_dump(exclude_unset=True, exclude_none=True)

        if changes.get("is_active") is False:
            active_delivery = self.delivery_repository.get_active_by_driver(
                driver_id
            )
            if active_delivery is not None:
                raise InvalidDeliveryTransitionError(
                    "A driver with an active delivery cannot be deactivated"
                )

        updated = self.driver_repository.update(driver_id, changes)
        if updated is None:
            raise DriverNotFoundError(driver_id)

        return Driver(**updated)

    def get_deliveries(self) -> list[Delivery]:
        return [
            Delivery(**delivery)
            for delivery in self.delivery_repository.get_all()
        ]

    def create_delivery(self, order_id: str) -> Delivery:
        """Create a delivery only after the restaurant marks the order ready."""
        order_data = self.order_repository.get_by_id(order_id)
        if order_data is None:
            raise DeliveryNotFoundError(
                f"Order '{order_id}' was not found"
            )

        if order_data["status"] != "ready_for_pickup":
            raise InvalidDeliveryTransitionError(
                "A delivery can only be created for an order that is ready for pickup"
            )

        if self.delivery_repository.get_by_order(order_id) is not None:
            raise InvalidDeliveryTransitionError(
                "This order already has a delivery"
            )

        try:
            created = self.delivery_repository.create(
                order_id=order_id,
                restaurant_id=order_data["restaurant_id"],
                customer_id=order_data["customer_id"],
            )
        except ValueError as exc:
            raise InvalidDeliveryTransitionError(str(exc)) from exc

        return Delivery(**created)

    def assign_driver(
        self,
        delivery_id: str,
        driver_id: str,
    ) -> Delivery:
        delivery = self.delivery_repository.get_by_id(delivery_id)
        if delivery is None:
            raise DeliveryNotFoundError(delivery_id)

        if delivery["status"] not in {"pending_assignment", "assigned"}:
            raise InvalidDeliveryTransitionError(
                "A driver can only be assigned before dispatch"
            )

        driver = self.driver_repository.get_by_id(driver_id)
        if driver is None:
            raise DriverNotFoundError(driver_id)

        if not driver["is_active"]:
            raise InvalidDeliveryTransitionError(
                "An inactive driver cannot be assigned"
            )

        active = self.delivery_repository.get_active_by_driver(driver_id)
        if active is not None and active["id"] != delivery_id:
            raise InvalidDeliveryTransitionError(
                "This driver already has an active delivery"
            )

        updated = self.delivery_repository.assign_driver(
            delivery_id,
            driver_id,
        )
        if updated is None:
            raise DeliveryNotFoundError(delivery_id)

        return Delivery(**updated)

    def dispatch(self, delivery_id: str) -> tuple[Delivery, Order]:
        """Dispatch a delivery and advance its order, compensating on failure."""
        delivery = self.delivery_repository.get_by_id(delivery_id)
        if delivery is None:
            raise DeliveryNotFoundError(delivery_id)

        if delivery["status"] != "assigned" or not delivery.get("driver_id"):
            raise InvalidDeliveryTransitionError(
                "A delivery must have an assigned driver before dispatch"
            )

        order = self.order_repository.get_by_id(delivery["order_id"])
        if order is None:
            raise DeliveryNotFoundError(
                f"Order '{delivery['order_id']}' was not found"
            )

        if order["status"] != "ready_for_pickup":
            raise InvalidDeliveryTransitionError(
                "The linked order must be ready for pickup before dispatch"
            )

        timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        updated_delivery = self.delivery_repository.update_status(
            delivery_id,
            "out_for_delivery",
            dispatched_at=timestamp,
        )
        if updated_delivery is None:
            raise DeliveryNotFoundError(delivery_id)

        try:
            updated_order = self.order_repository.update_status(
                order["id"],
                "out_for_delivery",
            )
            if updated_order is None:
                raise DeliveryNotFoundError(order["id"])
        except Exception as exc:
            self._restore_delivery(delivery)
            raise InvalidDeliveryTransitionError(
                "Order update failed; delivery dispatch was rolled back"
            ) from exc

        return Delivery(**updated_delivery), Order(**updated_order)

    def complete(self, delivery_id: str) -> tuple[Delivery, Order]:
        """Complete a delivery and mark its linked order delivered."""
        delivery = self.delivery_repository.get_by_id(delivery_id)
        if delivery is None:
            raise DeliveryNotFoundError(delivery_id)

        if delivery["status"] != "out_for_delivery":
            raise InvalidDeliveryTransitionError(
                "Only an out-for-delivery delivery can be completed"
            )

        order = self.order_repository.get_by_id(delivery["order_id"])
        if order is None:
            raise DeliveryNotFoundError(
                f"Order '{delivery['order_id']}' was not found"
            )

        if order["status"] != "out_for_delivery":
            raise InvalidDeliveryTransitionError(
                "The linked order must also be out for delivery"
            )

        timestamp = datetime.now(timezone.utc).isoformat(timespec="seconds")
        updated_delivery = self.delivery_repository.update_status(
            delivery_id,
            "delivered",
            delivered_at=timestamp,
        )
        if updated_delivery is None:
            raise DeliveryNotFoundError(delivery_id)

        try:
            updated_order = self.order_repository.update_status(
                order["id"],
                "delivered",
            )
            if updated_order is None:
                raise DeliveryNotFoundError(order["id"])
        except Exception as exc:
            self._restore_delivery(delivery)
            raise InvalidDeliveryTransitionError(
                "Order update failed; delivery completion was rolled back"
            ) from exc

        return Delivery(**updated_delivery), Order(**updated_order)

    def _restore_delivery(self, previous: dict[str, Any]) -> None:
        """Compensate for a failed order write after a delivery write."""
        try:
            restored = self.delivery_repository.update_status(
                previous["id"],
                previous["status"],
                driver_id=previous.get("driver_id"),
                assigned_at=previous.get("assigned_at"),
                dispatched_at=previous.get("dispatched_at"),
                delivered_at=previous.get("delivered_at"),
            )
            if restored is None:
                raise DeliveryNotFoundError(previous["id"])
        except Exception as rollback_error:
            raise DeliveryConsistencyError(
                "The order update failed and the delivery rollback also failed"
            ) from rollback_error
