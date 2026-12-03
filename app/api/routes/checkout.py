from typing import Annotated

from fastapi import APIRouter, Body, Depends, HTTPException, status

from app.api.dependencies.auth import CurrentCustomer, require_roles
from app.api.dependencies.services import get_checkout_service
from app.repositories.order_repository import InvalidOrderError
from app.schemas.customer import DeliveryAddress
from app.schemas.order import Order
from app.services.checkout_service import (
    CheckoutCartCloseError,
    CheckoutCartNotFoundError,
    CheckoutCustomerNotFoundError,
    CheckoutInvalidCartQuantityError,
    CheckoutMenuItemNotFoundError,
    CheckoutMenuItemUnavailableError,
    CheckoutRestaurantClosedError,
    CheckoutRestaurantMismatchError,
    CheckoutRestaurantNotFoundError,
    CheckoutService,
    EmptyCheckoutCartError,
    InactiveCheckoutCustomerError,
)


router = APIRouter(
    prefix="/checkout",
    tags=["Checkout"],
    dependencies=[Depends(require_roles("customer"))],
)

CheckoutServiceDependency = Annotated[
    CheckoutService, Depends(get_checkout_service)
]


@router.post(
    "",
    response_model=Order,
    status_code=status.HTTP_201_CREATED,
    summary="Checkout cart",
    description=(
        "Create an order from the authenticated customer's active cart. "
        "Prices and delivery fees are calculated using current server data."
    ),
    responses={
        403: {"description": "Customer account is inactive"},
        404: {"description": "Cart, customer, restaurant, or menu item not found"},
        409: {"description": "Cart is empty or checkout validation failed"},
        422: {"description": "Invalid order data"},
        500: {"description": "Order saved but cart could not be closed"},
    },
)
def checkout(
    customer: CurrentCustomer,
    service: CheckoutServiceDependency,
    delivery_address: DeliveryAddress | None = Body(default=None),
) -> Order:
    try:
        return service.checkout(customer.id, delivery_address)
    except InactiveCheckoutCustomerError as exc:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Customer account is inactive",
        ) from exc
    except (
        CheckoutCustomerNotFoundError,
        CheckoutCartNotFoundError,
        CheckoutMenuItemNotFoundError,
        CheckoutRestaurantNotFoundError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=str(exc),
        ) from exc
    except (
        EmptyCheckoutCartError,
        CheckoutInvalidCartQuantityError,
        CheckoutMenuItemUnavailableError,
        CheckoutRestaurantClosedError,
        CheckoutRestaurantMismatchError,
    ) as exc:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail=str(exc),
        ) from exc
    except InvalidOrderError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail=str(exc),
        ) from exc
    except CheckoutCartCloseError as exc:
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=str(exc),
        ) from exc
