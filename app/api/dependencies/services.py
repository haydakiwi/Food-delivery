"""Central construction and injectable accessors for repositories/services."""

from functools import partial

from app.core.config import (
    AUTH_SECRET,
    AUTH_TOKEN_TTL_SECONDS,
    CARTS_PATH,
    CUSTOMERS_PATH,
    DATA_PATH,
    DELIVERIES_PATH,
    DRIVERS_PATH,
    MENU_ITEMS_PATH,
    ORDERS_PATH,
    PASSWORD_HASH_ITERATIONS,
)
from app.repositories.cart_repository import CartRepository
from app.repositories.customer_repository import CustomerRepository
from app.repositories.delivery_repository import DeliveryRepository
from app.repositories.driver_repository import DriverRepository
from app.repositories.menu_item_repository import MenuItemRepository
from app.repositories.order_repository import OrderRepository
from app.repositories.restaurant_repository import RestaurantRepository
from app.services.auth_service import AuthService, hash_password
from app.services.cart_service import CartService
from app.services.checkout_service import CheckoutService
from app.services.customer_service import CustomerService
from app.services.delivery_service import DeliveryService
from app.services.order_service import OrderService
from app.services.report_service import ReportService
from app.services.restaurant_service import RestaurantService


customer_repository = CustomerRepository(CUSTOMERS_PATH)
restaurant_repository = RestaurantRepository(DATA_PATH)
menu_item_repository = MenuItemRepository(MENU_ITEMS_PATH)
cart_repository = CartRepository(CARTS_PATH)
order_repository = OrderRepository(ORDERS_PATH)
driver_repository = DriverRepository(DRIVERS_PATH)
delivery_repository = DeliveryRepository(DELIVERIES_PATH)

customer_service = CustomerService(
    customer_repository,
    password_hasher=partial(hash_password, iterations=PASSWORD_HASH_ITERATIONS),
)
auth_service = AuthService(
    customer_repository,
    secret=AUTH_SECRET,
    token_ttl_seconds=AUTH_TOKEN_TTL_SECONDS,
)
restaurant_service = RestaurantService(
    restaurant_repository,
    menu_item_repository,
    customer_repository,
)
cart_service = CartService(
    cart_repository,
    customer_repository,
    restaurant_repository,
    menu_item_repository,
)
checkout_service = CheckoutService(
    cart_repository,
    customer_repository,
    restaurant_repository,
    menu_item_repository,
    order_repository,
)
report_service = ReportService(order_repository, restaurant_repository)
order_service = OrderService(
    order_repository, restaurant_repository, delivery_repository
)
delivery_service = DeliveryService(
    delivery_repository, driver_repository, order_repository
)


def get_customer_service() -> CustomerService:
    return customer_service


def get_auth_service() -> AuthService:
    return auth_service


def get_restaurant_service() -> RestaurantService:
    return restaurant_service


def get_cart_service() -> CartService:
    return cart_service


def get_checkout_service() -> CheckoutService:
    return checkout_service


def get_order_repository() -> OrderRepository:
    return order_repository


def get_driver_repository() -> DriverRepository:
    return driver_repository


def get_delivery_repository() -> DeliveryRepository:
    return delivery_repository


def get_report_service() -> ReportService:
    return report_service


def get_order_service() -> OrderService:
    return order_service


def get_delivery_service() -> DeliveryService:
    return delivery_service
