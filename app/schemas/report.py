from pydantic import BaseModel, Field


class RestaurantRevenue(BaseModel):
    restaurant_id: str
    restaurant_name: str
    revenue: float = Field(ge=0)
    delivered_order_count: int = Field(ge=0)


class TopMenuItem(BaseModel):
    menu_item_id: str
    name: str
    quantity: int = Field(ge=0)


class OrderStatusCount(BaseModel):
    status: str
    count: int = Field(ge=0)
