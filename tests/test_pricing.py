from datetime import date

import pytest

from quote_agent.catalogue import find_products, load_catalogue
from quote_agent.models import EnquiryDetails
from quote_agent.pricing import build_quote, check_deadline, delivery_cost, discount_rate, state_for_postcode

TODAY = date(2027, 1, 10)


@pytest.mark.parametrize("postcode,state", [
    ("3220", "VIC"), ("2000", "NSW"), ("2600", "ACT"), ("4000", "QLD"), ("5000", "SA"),
    ("6000", "WA"), ("7000", "TAS"), ("0800", "NT"),
])
def test_state_for_postcode(postcode, state):
    assert state_for_postcode(postcode) == state


@pytest.mark.parametrize("bad", ["", "322", "32200", "abcd", "1234"])
def test_invalid_postcode(bad):
    with pytest.raises(ValueError):
        state_for_postcode(bad)


@pytest.mark.parametrize("qty,rate", [(1, 0.0), (9, 0.0), (10, 0.05), (20, 0.08), (49, 0.08), (50, 0.12)])
def test_discount_tiers(qty, rate):
    assert discount_rate(qty) == rate


def test_delivery_cost_vic():
    assert delivery_cost("3220", 12) == 95.0 + 6.0 * 12


def test_deadline_met_and_missed():
    ok, _ = check_deadline(14, "2027-03-31", TODAY)
    late, note = check_deadline(14, "2027-01-20", TODAY)
    assert ok is True
    assert late is False and "after" in note


def test_no_deadline():
    ok, note = check_deadline(10, None, TODAY)
    assert ok is None and "10 days" in note


def test_build_quote_totals():
    product = next(p for p in load_catalogue() if p.sku == "BOL-RM-SS-114")
    quote = build_quote(product, 12, "3220", "2027-03-31", TODAY)
    assert quote.line.line_total == 6240.00          # 12 x 520
    assert quote.discount == 312.00                  # 5% for 10+
    assert quote.delivery == 167.00                  # 95 + 6 x 12
    assert quote.subtotal == 6095.00
    assert quote.gst == 609.50
    assert quote.total == 6704.50
    assert quote.deadline_ok is True


def test_out_of_stock_adds_lead_time():
    product = next(p for p in load_catalogue() if p.sku == "BOL-FD-SS-90")  # stock 0
    quote = build_quote(product, 2, "3000", None, TODAY)
    assert quote.lead_time_days == product.lead_time_days + 14


def test_find_products_filters_and_sorts():
    matches = find_products(EnquiryDetails(product_type="fixed", material="galvanised steel"))
    assert [p.sku for p in matches] == ["BOL-FX-GV-165", "BOL-FX-GV-165-SM"]


def test_find_products_prefers_in_stock():
    matches = find_products(EnquiryDetails(product_type="fold-down"))
    assert matches[-1].stock == 0
