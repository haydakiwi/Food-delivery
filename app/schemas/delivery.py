from typing import Literal

from pydantic import BaseModel, Field

from app.schemas.order import Order


DeliveryStatus = Literal[
    "pending_assignment",
    "assigned",
    "out_for_delivery",
    "delivered",
]


class DeliveryCreate(BaseModel):
    order_id: str = Field(min_length=1)


class DeliveryAssignment(BaseModel):
    driver_id: str = Field(min_length=1)


class Delivery(BaseModel):
    id: str
    order_id: str
    restaurant_id: str
    customer_id: str
    driver_id: str | None = None
    status: DeliveryStatus = "pending_assignment"
    created_at: str
    assigned_at: str | None = None
    dispatched_at: str | None = None
    delivered_at: str | None = None


class DeliveryOrderUpdate(BaseModel):
    """Result of dispatching or completing a delivery."""

    delivery: Delivery
    order: Order