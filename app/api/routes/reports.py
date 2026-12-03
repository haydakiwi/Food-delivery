from typing import Annotated

from fastapi import APIRouter, Depends, Query, status

from app.api.dependencies.auth import require_roles
from app.api.dependencies.services import get_report_service
from app.schemas.report import OrderStatusCount, RestaurantRevenue, TopMenuItem
from app.services.report_service import ReportService


router = APIRouter(
    prefix="/reports",
    tags=["Reports"],
    dependencies=[Depends(require_roles("admin"))],
)

ReportServiceDependency = Annotated[ReportService, Depends(get_report_service)]


@router.get(
    "/revenue-by-restaurant",
    response_model=list[RestaurantRevenue],
    status_code=status.HTTP_200_OK,
    summary="Report delivered revenue by restaurant",
    description=(
        "Sum delivered-order subtotals by restaurant. Delivery fees and "
        "cancelled orders are excluded."
    ),
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Administrator role required"},
    },
)
def revenue_by_restaurant(
    service: ReportServiceDependency,
) -> list[RestaurantRevenue]:
    return service.revenue_by_restaurant()


@router.get(
    "/top-items",
    response_model=list[TopMenuItem],
    status_code=status.HTTP_200_OK,
    summary="Report most-ordered menu items",
    description=(
        "Rank immutable order-item snapshots by quantity. Cancelled orders "
        "are excluded and ties are sorted by name then item ID."
    ),
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Administrator role required"},
    },
)
def top_items(
    service: ReportServiceDependency,
    limit: Annotated[int, Query(ge=1, le=100)] = 10,
) -> list[TopMenuItem]:
    return service.top_items(limit)


@router.get(
    "/order-status-counts",
    response_model=list[OrderStatusCount],
    status_code=status.HTTP_200_OK,
    summary="Report order counts by status",
    description="Return all agreed lifecycle statuses, including zero counts.",
    responses={
        401: {"description": "Authentication required"},
        403: {"description": "Administrator role required"},
    },
)
def order_status_counts(
    service: ReportServiceDependency,
) -> list[OrderStatusCount]:
    return service.order_status_counts()
