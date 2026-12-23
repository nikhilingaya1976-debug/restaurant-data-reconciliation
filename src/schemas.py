from datetime import date
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class Payment(BaseModel):
    model_config = ConfigDict(strict=True, extra="forbid", str_strip_whitespace=True,
                              str_min_length=1)
    source: Literal["pos", "delivery_app"]
    order_id: str
    day: date
    cents: int = Field(ge=0, le=10**12)


class Sale(Payment):
    venue: str
    item: str
    category: Literal["Entree", "Side", "Beverage", "Dessert", "Fee"]
    confidence: Literal["high", "low"]
