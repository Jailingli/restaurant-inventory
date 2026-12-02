from datetime import date
from decimal import Decimal
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator


class LoginRequest(BaseModel):
    username: str
    password: str


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class ProductCreate(BaseModel):
    product_code: str = Field(min_length=1, max_length=32)
    name: str = Field(min_length=1, max_length=128)
    category_id: int | None = None
    brand: str | None = None
    specification: str | None = None
    base_unit: str
    purchase_unit: str
    conversion_rate: Decimal = Field(default=Decimal("1"), gt=0)
    min_stock: Decimal = Decimal("0")
    max_stock: Decimal = Decimal("0")
    storage_location: str | None = None
    shelf_life_days: int | None = None


class ProductResponse(ProductCreate):
    model_config = ConfigDict(from_attributes=True)
    id: int
    is_active: bool


class InboundLine(BaseModel):
    product_id: int | None = None
    custom_product: ProductCreate | None = None
    purchase_qty: Decimal = Field(gt=0)
    production_date: date | None = None
    expiry_date: date | None = None
    batch_no: str = ""

    @model_validator(mode="after")
    def require_existing_or_custom_product(self):
        if (self.product_id is None) == (self.custom_product is None):
            raise ValueError("请选择已有商品或填写自定义商品，且只能选择一种")
        if self.expiry_date and self.production_date and self.expiry_date < self.production_date:
            raise ValueError("到期日期不能早于生产日期")
        return self


class InboundCreate(BaseModel):
    order_date: date
    remark: str | None = None
    items: list[InboundLine] = Field(min_length=1)


class OutboundLine(BaseModel):
    product_id: int
    qty: Decimal = Field(gt=0)


class OutboundCreate(BaseModel):
    department: str
    outbound_date: date
    remark: str | None = None
    items: list[OutboundLine] = Field(min_length=1)


class UserCreate(BaseModel):
    username: str = Field(min_length=3, max_length=64)
    display_name: str = Field(min_length=1, max_length=64)
    password: str = Field(min_length=8, max_length=128)


class UserResponse(BaseModel):
    id: int
    username: str
    display_name: str
    role_code: str
    role_name: str
    is_active: bool


class CurrentUserResponse(UserResponse):
    is_admin: bool


class RejectRequest(BaseModel):
    reason: str = Field(min_length=1, max_length=200)


class AdjustmentCreate(BaseModel):
    adjustment_type: Literal["return", "scrap"]
    product_id: int
    qty: Decimal = Field(gt=0)
    batch_id: int | None = None
    reason: str = Field(min_length=2, max_length=200)
