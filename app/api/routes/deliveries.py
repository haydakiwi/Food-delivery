from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies.auth import require_roles
from app.api.dependencies.services import get_delivery_service
from app.schemas.delivery import (
    Delivery,
    DeliveryAssignment,
    DeliveryCreate,
    DeliveryOrderUpdate,
)
from app.services.delivery_service import (
    DeliveryConsistencyError,
    DeliveryNotFoundError,
    DeliveryService,
    DriverNotFoundError,
    InvalidDeliveryTransitionError,
)


router = APIRouter(
    prefix="/deliveries",
    tags=["Deliveries"],
    dependencies=[Depends(require_roles("delivery_manager", "admin"))],
)

DeliveryServiceDependency = Annotated[
    DeliveryService, Depends(get_delivery_service)
]


@router.get(
    "",
    response_model=list[Delivery],
    summary="List deliveries",
)
def get_deliveries(
    service: DeliveryServiceDependency,
) -> list[Delivery]:
    return service.get_deliveries()


@router.post(
    "",
    response_model=Delivery,
    status_code=status.HTTP_201_CREATED,
    summary="Create a delivery for a ready order",
)
def create_delivery(
    data: DeliveryCreate,
    service: DeliveryServiceDependency,
) -> Delivery:
    try:
        return service.create_delivery(data.order_id)
    except DeliveryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except InvalidDeliveryTransitionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.post(
    "/{delivery_id}/assign",
    response_model=Delivery,
    summary="Assign a driver to a delivery",
)
def assign_driver(
    delivery_id: str,
    data: DeliveryAssignment,
    service: DeliveryServiceDependency,
) -> Delivery:
    try:
        return service.assign_driver(delivery_id, data.driver_id)
    except (DeliveryNotFoundError, DriverNotFoundError) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except InvalidDeliveryTransitionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc


@router.post(
    "/{delivery_id}/dispatch",
    response_model=DeliveryOrderUpdate,
    summary="Dispatch a delivery",
    description=(
        "Move an assigned delivery and its linked ready order "
        "to out_for_delivery."
    ),
)
def dispatch_delivery(
    delivery_id: str,
    service: DeliveryServiceDependency,
) -> DeliveryOrderUpdate:
    try:
        delivery, order = service.dispatch(delivery_id)
        return DeliveryOrderUpdate(delivery=delivery, order=order)
    except DeliveryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except InvalidDeliveryTransitionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except DeliveryConsistencyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Delivery state could not be safely restored",
        ) from exc


@router.post(
    "/{delivery_id}/complete",
    response_model=DeliveryOrderUpdate,
    summary="Complete a delivery",
    description=(
        "Mark an out-for-delivery delivery and its linked order as delivered."
    ),
)
def complete_delivery(
    delivery_id: str,
    service: DeliveryServiceDependency,
) -> DeliveryOrderUpdate:
    try:
        delivery, order = service.complete(delivery_id)
        return DeliveryOrderUpdate(delivery=delivery, order=order)
    except DeliveryNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except InvalidDeliveryTransitionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except DeliveryConsistencyError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail="Delivery state could not be safely restored",
        ) from exc