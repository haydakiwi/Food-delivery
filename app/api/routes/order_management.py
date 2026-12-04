from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status

from app.api.dependencies.auth import CurrentCustomer, require_roles
from app.api.dependencies.services import get_order_service
from app.schemas.order import Order, OrderStatus, OrderStatusUpdate
from app.services.order_service import (
    InvalidOrderTransitionError,
    OrderNotFoundError,
    OrderPermissionError,
    OrderService,
)


router = APIRouter(prefix="/orders", tags=["Order Management"])

OrderServiceDependency = Annotated[
    OrderService, Depends(get_order_service)
]

RestaurantManager = Annotated[
    CurrentCustomer,
    Depends(require_roles("restaurant_owner", "admin")),
]

CustomerOnly = Annotated[
    CurrentCustomer,
    Depends(require_roles("customer")),
]

DeliveryManager = Annotated[
    CurrentCustomer,
    Depends(require_roles("delivery_manager", "admin")),
]


@router.get(
    "/manage",
    response_model=list[Order],
    summary="List orders for delivery management",
    description=(
        "Allow delivery managers and administrators to view orders, "
        "optionally filtered by status."
    ),
)
def get_manageable_orders(
    manager: DeliveryManager,
    service: OrderServiceDependency,
    order_status: Annotated[
        OrderStatus | None,
        Query(alias="status"),
    ] = None,
) -> list[Order]:
    return service.get_manageable_orders(order_status)


@router.post(
    "/{order_id}/cancel",
    response_model=Order,
    status_code=status.HTTP_200_OK,
    summary="Cancel an order",
    description=(
        "Allow a customer to cancel their own order while it is placed "
        "or accepted. Orders with delivery records cannot be cancelled."
    ),
)
def cancel_order(
    order_id: str,
    customer: CustomerOnly,
    service: OrderServiceDependency,
) -> Order:
    try:
        return service.cancel_order(order_id, customer.id)
    except OrderNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{order_id}' not found",
        ) from exc
    except InvalidOrderTransitionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.patch(
    "/{order_id}/status",
    response_model=Order,
    status_code=status.HTTP_200_OK,
    summary="Advance an order's restaurant lifecycle",
    description=(
        "Allow the owning restaurant manager or an administrator to "
        "advance an order through accepted, preparing, and ready_for_pickup."
    ),
)
def update_order_status(
    order_id: str,
    data: OrderStatusUpdate,
    manager: RestaurantManager,
    service: OrderServiceDependency,
) -> Order:
    try:
        return service.advance_restaurant_order(
            order_id=order_id,
            new_status=data.new_status,
            actor_id=manager.id,
            actor_role=manager.role,
        )
    except OrderNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Order '{order_id}' not found",
        ) from exc
    except OrderPermissionError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail=str(exc),
        ) from exc
    except InvalidOrderTransitionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
