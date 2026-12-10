"""Product catalogue lookup. Deterministic, so the model never invents products or prices."""

from __future__ import annotations

import json
from functools import lru_cache
from pathlib import Path

from .models import EnquiryDetails, Product

DATA_FILE = Path(__file__).resolve().parents[2] / "data" / "products.json"


@lru_cache
def load_catalogue(path: Path = DATA_FILE) -> tuple[Product, ...]:
    return tuple(Product(**item) for item in json.loads(path.read_text()))


def find_products(details: EnquiryDetails, catalogue: tuple[Product, ...] | None = None) -> list[Product]:
    """Return products matching the enquiry, best match first.

    Type must match. Material and install type narrow the list when given.
    In-stock products sort before out-of-stock ones, then cheapest first.
    """
    products = catalogue if catalogue is not None else load_catalogue()
    matches = [p for p in products if p.type == details.product_type]
    if details.material:
        matches = [p for p in matches if p.material == details.material]
    if details.install_type:
        matches = [p for p in matches if p.install == details.install_type]
    return sorted(matches, key=lambda p: (p.stock == 0, p.unit_price))
