from datetime import datetime, timezone
from typing import Any

from pydantic import ValidationError

from app.repositories.json_repository import JsonRepository, RepositoryDataError
from app.schemas.delivery import Delivery, DeliveryStatus


class DeliveryDataError(RepositoryDataError):
    """Raised when the delivery data file is missing or malformed."""


class DeliveryRepository(JsonRepository):
    entity_name = "delivery"
    id_prefix = "delivery"
    error_class = DeliveryDataError
    required_fields = (
        "order_id",
        "restaurant_id",
        "customer_id",
        "status",
        "created_at",
    )

    def create(
        self,
        order_id: str,
        restaurant_id: str,
        customer_id: str,
    ) -> dict[str, Any]:
        """Create one delivery record for an order."""
        if self.get_by_order(order_id) is not None:
            raise ValueError(f"Order '{order_id}' already has a delivery")

        record = {
            "order_id": order_id,
            "restaurant_id": restaurant_id,
            "customer_id": customer_id,
            "driver_id": None,
            "status": "pending_assignment",
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
            "assigned_at": None,
            "dispatched_at": None,
            "delivered_at": None,
        }
        return self._insert(record)

    def get_by_order(self, order_id: str) -> dict[str, Any] | None:
        for delivery in self._load():
            if delivery["order_id"] == order_id:
                return delivery
        return None

    def get_by_driver(self, driver_id: str) -> list[dict[str, Any]]:
        return [
            delivery
            for delivery in self._load()
            if delivery.get("driver_id") == driver_id
        ]

    def get_active_by_driver(self, driver_id: str) -> dict[str, Any] | None:
        active_statuses = {"assigned", "out_for_delivery"}

        for delivery in self._load():
            if (
                delivery.get("driver_id") == driver_id
                and delivery.get("status") in active_statuses
            ):
                return delivery

        return None

    def update_status(
        self,
        delivery_id: str,
        new_status: DeliveryStatus,
        **changes: Any,
    ) -> dict[str, Any] | None:
        """Persist delivery status and associated lifecycle timestamps."""
        updated = self._update_record(
            delivery_id,
            {"status": new_status, **changes},
        )

        if updated is None:
            return None

        try:
            return Delivery(**updated).model_dump()
        except ValidationError as exc:
            raise DeliveryDataError(
                f"Updated delivery '{delivery_id}' is invalid: {exc}"
            ) from exc

    def assign_driver(
        self,
        delivery_id: str,
        driver_id: str,
    ) -> dict[str, Any] | None:
        return self.update_status(
            delivery_id,
            "assigned",
            driver_id=driver_id,
            assigned_at=datetime.now(timezone.utc).isoformat(timespec="seconds"),
        )

    def _load(self) -> list[dict[str, Any]]:
        deliveries = super()._load()

        for index, delivery in enumerate(deliveries):
            try:
                Delivery(**delivery)
            except ValidationError as exc:
                raise DeliveryDataError(
                    f"Delivery at position {index} is invalid: "
                    f"{exc.errors()[0]['msg']}"
                ) from exc

        order_ids = [delivery["order_id"] for delivery in deliveries]
        if len(order_ids) != len(set(order_ids)):
            raise DeliveryDataError("An order cannot have more than one delivery")

        return deliveries