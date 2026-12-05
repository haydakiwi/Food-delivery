from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status

from app.api.dependencies.auth import require_roles
from app.api.dependencies.services import get_delivery_service
from app.schemas.driver import Driver, DriverCreate, DriverUpdate
from app.services.delivery_service import (
    DeliveryService,
    DriverNotFoundError,
    InvalidDeliveryTransitionError,
)


router = APIRouter(
    prefix="/drivers",
    tags=["Drivers"],
    dependencies=[Depends(require_roles("delivery_manager", "admin"))],
)

DeliveryServiceDependency = Annotated[
    DeliveryService, Depends(get_delivery_service)
]


@router.get(
    "",
    response_model=list[Driver],
    summary="List delivery drivers",
)
def get_drivers(
    service: DeliveryServiceDependency,
) -> list[Driver]:
    return service.get_drivers()


@router.post(
    "",
    response_model=Driver,
    status_code=status.HTTP_201_CREATED,
    summary="Create a delivery driver",
)
def create_driver(
    data: DriverCreate,
    service: DeliveryServiceDependency,
) -> Driver:
    return service.create_driver(data)


@router.patch(
    "/{driver_id}",
    response_model=Driver,
    summary="Update a delivery driver",
)
def update_driver(
    driver_id: str,
    data: DriverUpdate,
    service: DeliveryServiceDependency,
) -> Driver:
    try:
        return service.update_driver(driver_id, data)
    except DriverNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Driver '{driver_id}' not found",
        ) from exc
    except InvalidDeliveryTransitionError as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc