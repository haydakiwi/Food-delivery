from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Path, Query, status

from app.api.dependencies.auth import require_roles
from app.api.dependencies.services import (
    get_order_repository,
    get_restaurant_service,
)
from app.schemas.customer import CustomerPublic
from app.repositories.order_repository import OrderRepository
from app.schemas.menu import Menu
from app.schemas.order import Order
from app.schemas.menu_item import MenuItem, MenuItemCreate, MenuItemUpdate
from app.schemas.restaurant import Restaurant, RestaurantCreate, RestaurantUpdate
from app.services.restaurant_service import (
    DuplicateRestaurantNameError,
    InvalidRestaurantOwnerError,
    MenuItemNotFoundError,
    RestaurantNotFoundError,
    RestaurantService,
)


router = APIRouter(prefix="/restaurants", tags=["Restaurants"])

RestaurantServiceDependency = Annotated[
    RestaurantService, Depends(get_restaurant_service)
]
OrderRepositoryDependency = Annotated[
    OrderRepository, Depends(get_order_repository)
]
RestaurantManager = Annotated[
    CustomerPublic,
    Depends(require_roles("restaurant_owner", "admin")),
]
Administrator = Annotated[
    CustomerPublic,
    Depends(require_roles("admin")),
]


def _authorize_restaurant_management(
    restaurant_id: str,
    manager: CustomerPublic,
    service: RestaurantService,
) -> None:
    restaurant = service.get_restaurant(restaurant_id)
    if manager.role == "admin":
        return
    if restaurant.owner_id != manager.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Restaurant owners may only manage their own restaurant",
        )


@router.get(
    "",
    response_model=list[Restaurant],
    status_code=status.HTTP_200_OK,
    summary="List restaurants",
    description=(
        "Return all restaurants, optionally filtered by a case-insensitive name "
        "search, cuisine, and open status."
    ),
)
def get_restaurants(
    service: RestaurantServiceDependency,
    search: Annotated[
        str | None,
        Query(description="Case-insensitive text to find in a restaurant name"),
    ] = None,
    cuisine: Annotated[
        str | None,
        Query(description="Case-insensitive exact cuisine filter"),
    ] = None,
    is_open: Annotated[
        bool | None,
        Query(description="Filter by whether the restaurant is currently open"),
    ] = None,
) -> list[Restaurant]:
    return service.get_all_restaurants(
        search=search,
        cuisine=cuisine,
        is_open=is_open,
    )


@router.get(
    "/{restaurant_id}",
    response_model=Restaurant,
    status_code=status.HTTP_200_OK,
    summary="Get restaurant details",
    description="Return the details of one restaurant using its stable identifier.",
    responses={404: {"description": "Restaurant not found"}},
)
def get_restaurant(
    restaurant_id: Annotated[
        str,
        Path(description="Stable restaurant identifier", examples=["rest_001"]),
    ],
    service: RestaurantServiceDependency,
) -> Restaurant:
    try:
        return service.get_restaurant(restaurant_id)
    except RestaurantNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found",
        ) from exc


@router.get(
    "/{restaurant_id}/orders",
    response_model=list[Order],
    status_code=status.HTTP_200_OK,
    summary="Get orders for a restaurant",
    description=(
        "Return orders belonging to a restaurant, newest first. "
        "Restaurant owners can only access their own restaurant's orders; "
        "administrators can access any restaurant's orders."
    ),
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Owner of this restaurant or administrator required"},
        404: {"description": "Restaurant not found"},
    },
)
def get_restaurant_orders(
    restaurant_id: str,
    manager: RestaurantManager,
    service: RestaurantServiceDependency,
    order_repository: OrderRepositoryDependency,
) -> list[Order]:
    try:
        _authorize_restaurant_management(restaurant_id, manager, service)
    except RestaurantNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found",
        ) from exc

    return [
        Order(**order)
        for order in order_repository.get_by_restaurant(restaurant_id)
    ]


@router.get(
    "/{restaurant_id}/menu",
    response_model=Menu,
    status_code=status.HTTP_200_OK,
    summary="Get a restaurant menu",
    description="Return all menu items belonging to the selected restaurant.",
    responses={404: {"description": "Restaurant not found"}},
)
def get_restaurant_menu(
    restaurant_id: Annotated[
        str,
        Path(description="Stable restaurant identifier", examples=["rest_001"]),
    ],
    service: RestaurantServiceDependency,
) -> Menu:
    try:
        return service.get_menu(restaurant_id)
    except RestaurantNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found",
        ) from exc


@router.get(
    "/{restaurant_id}/menu/items/{item_id}",
    response_model=MenuItem,
    status_code=status.HTTP_200_OK,
    summary="Get a menu item",
    description="Return one menu item belonging to the selected restaurant.",
    responses={
        404: {"description": "Restaurant or menu item not found"},
    },
)
def get_restaurant_menu_item(
    restaurant_id: Annotated[
        str,
        Path(description="Stable restaurant identifier", examples=["rest_001"]),
    ],
    service: RestaurantServiceDependency,
    item_id: Annotated[
        str,
        Path(description="Stable menu-item identifier", examples=["item_001"]),
    ],
) -> MenuItem:
    try:
        return service.get_menu_item(restaurant_id, item_id)
    except RestaurantNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found",
        ) from exc
    except MenuItemNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                f"Menu item '{item_id}' was not found for restaurant "
                f"'{restaurant_id}'"
            ),
        ) from exc


@router.post(
    "",
    response_model=Restaurant,
    status_code=status.HTTP_201_CREATED,
    summary="Create a restaurant",
    description="Create a new restaurant with a server-generated stable ID.",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Administrator role required"},
        400: {"description": "A restaurant with this name already exists"},
        422: {"description": "Invalid restaurant data"},
    },
)
def create_restaurant(
    data: RestaurantCreate,
    _admin: Administrator,
    service: RestaurantServiceDependency,
) -> Restaurant:
    try:
        return service.create_restaurant(data)
    except DuplicateRestaurantNameError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Restaurant '{data.name}' already exists",
        ) from exc
    except InvalidRestaurantOwnerError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail=f"'{data.owner_id}' is not an active restaurant owner",
        ) from exc


@router.patch(
    "/{restaurant_id}",
    response_model=Restaurant,
    status_code=status.HTTP_200_OK,
    summary="Update a restaurant",
    description="Update selected fields of an existing restaurant.",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Owner of this restaurant or administrator required"},
        400: {"description": "A restaurant with this name already exists"},
        404: {"description": "Restaurant not found"},
        422: {"description": "Invalid restaurant data"},
    },
)
def update_restaurant(
    restaurant_id: Annotated[
        str,
        Path(description="Stable restaurant identifier", examples=["rest_001"]),
    ],
    data: RestaurantUpdate,
    manager: RestaurantManager,
    service: RestaurantServiceDependency,
) -> Restaurant:
    try:
        _authorize_restaurant_management(restaurant_id, manager, service)
        return service.update_restaurant(restaurant_id, data)
    except RestaurantNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found",
        ) from exc
    except DuplicateRestaurantNameError as exc:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Restaurant '{data.name}' already exists",
        ) from exc


@router.post(
    "/{restaurant_id}/menu/items",
    response_model=MenuItem,
    status_code=status.HTTP_201_CREATED,
    summary="Add a menu item",
    description="Add a new menu item to an existing restaurant.",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Owner of this restaurant or administrator required"},
        404: {"description": "Restaurant not found"},
        422: {"description": "Invalid menu item data"},
    },
)
def create_menu_item(
    restaurant_id: Annotated[
        str,
        Path(description="Stable restaurant identifier", examples=["rest_001"]),
    ],
    data: MenuItemCreate,
    manager: RestaurantManager,
    service: RestaurantServiceDependency,
) -> MenuItem:
    try:
        _authorize_restaurant_management(restaurant_id, manager, service)
        return service.create_menu_item(restaurant_id, data)
    except RestaurantNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found",
        ) from exc


@router.patch(
    "/{restaurant_id}/menu/items/{item_id}",
    response_model=MenuItem,
    status_code=status.HTTP_200_OK,
    summary="Update a menu item",
    description="Update selected fields of a menu item belonging to a restaurant.",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Owner of this restaurant or administrator required"},
        404: {"description": "Restaurant or menu item not found"},
        422: {"description": "Invalid menu item data"},
    },
)
def update_menu_item(
    restaurant_id: Annotated[
        str,
        Path(description="Stable restaurant identifier", examples=["rest_001"]),
    ],
    item_id: Annotated[
        str,
        Path(description="Stable menu-item identifier", examples=["item_001"]),
    ],
    data: MenuItemUpdate,
    manager: RestaurantManager,
    service: RestaurantServiceDependency,
) -> MenuItem:
    try:
        _authorize_restaurant_management(restaurant_id, manager, service)
        return service.update_menu_item(restaurant_id, item_id, data)
    except RestaurantNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Restaurant '{restaurant_id}' not found",
        ) from exc
    except MenuItemNotFoundError as exc:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=(
                f"Menu item '{item_id}' was not found for restaurant "
                f"'{restaurant_id}'"
            ),
        ) from exc
