"""Data shapes shared by the agent, the tools and the tests."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field

ProductType = Literal["fixed", "removable", "fold-down", "flexible", "security"]
Material = Literal["stainless steel", "galvanised steel", "polyurethane", "carbon steel"]
InstallType = Literal["in-ground", "surface-mounted"]


class EnquiryDetails(BaseModel):
    """What the model extracts from a customer's free-text enquiry.

    Fields the customer didn't state are left null, never guessed.
    """

    customer_name: str | None = Field(None, description="Customer or company name, if given")
    product_type: ProductType | None = Field(None, description="Bollard type requested")
    material: Material | None = Field(None, description="Material requested")
    install_type: InstallType | None = Field(None, description="In-ground or surface-mounted")
    quantity: int | None = Field(None, description="Number of bollards")
    postcode: str | None = Field(None, description="Australian delivery postcode, 4 digits")
    needed_by: str | None = Field(None, description="Deadline as an ISO date (YYYY-MM-DD), if given")
    notes: str | None = Field(None, description="Anything else relevant, e.g. site details")


REQUIRED_FIELDS = ("product_type", "quantity", "postcode")


class Product(BaseModel):
    sku: str
    name: str
    type: ProductType
    material: Material
    install: InstallType
    unit_price: float
    lead_time_days: int
    stock: int


class QuoteLine(BaseModel):
    sku: str
    name: str
    quantity: int
    unit_price: float
    line_total: float


class Quote(BaseModel):
    line: QuoteLine
    discount_rate: float
    discount: float
    delivery: float
    subtotal: float
    gst: float
    total: float
    lead_time_days: int
    deadline_ok: bool | None
    deadline_note: str
