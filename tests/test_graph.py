"""Workflow tests with a fake model, so they run offline and cost nothing."""

from datetime import date

from langgraph.types import Command

from quote_agent.graph import build_graph
from quote_agent.models import EnquiryDetails

TODAY = date(2027, 1, 10)
CONFIG = {"configurable": {"thread_id": "test"}}


class FakeLLM:
    def __init__(self, details: EnquiryDetails):
        self.details = details
        self.write_calls: list[tuple[str, str]] = []

    def extract(self, system, text, schema):
        return self.details

    def write(self, system, text):
        self.write_calls.append((system, text))
        return "DRAFT EMAIL"


def test_full_quote_pauses_for_approval_then_approves():
    llm = FakeLLM(EnquiryDetails(product_type="removable", material="stainless steel",
                                 quantity=12, postcode="3220", needed_by="2027-03-31"))
    app = build_graph(llm, TODAY)

    paused = app.invoke({"enquiry": "12 removable SS bollards to 3220"}, CONFIG)
    assert "__interrupt__" in paused
    assert paused["quote"].total == 6704.50
    assert "6704.5" in llm.write_calls[-1][1]  # the draft prompt receives the exact figures

    final = app.invoke(Command(resume={"approved": True}), CONFIG)
    assert final["status"] == "approved"
    assert final["draft"] == "DRAFT EMAIL"


def test_reviewer_can_reject_and_edit():
    llm = FakeLLM(EnquiryDetails(product_type="flexible", quantity=5, postcode="2000"))
    app = build_graph(llm, TODAY)
    app.invoke({"enquiry": "5 flexible bollards to 2000"}, CONFIG)
    final = app.invoke(Command(resume={"approved": False, "draft": "Edited", "notes": "Check freight"}), CONFIG)
    assert final["status"] == "rejected"
    assert final["draft"] == "Edited"
    assert final["reviewer_notes"] == "Check freight"


def test_missing_details_asks_customer():
    llm = FakeLLM(EnquiryDetails(product_type="fixed"))  # no quantity or postcode
    app = build_graph(llm, TODAY)
    result = app.invoke({"enquiry": "Do you sell fixed bollards?"}, CONFIG)
    assert result["status"] == "needs_info"
    assert result["missing"] == ["quantity", "postcode"]
    assert "__interrupt__" not in result


def test_invalid_postcode_counts_as_missing():
    llm = FakeLLM(EnquiryDetails(product_type="fixed", quantity=4, postcode="1234"))
    result = build_graph(llm, TODAY).invoke({"enquiry": "4 fixed bollards to 1234"}, CONFIG)
    assert result["missing"] == ["postcode"]


def test_no_matching_product_offers_alternatives():
    llm = FakeLLM(EnquiryDetails(product_type="flexible", material="stainless steel",
                                 quantity=3, postcode="3000"))
    result = build_graph(llm, TODAY).invoke({"enquiry": "3 stainless flexible bollards"}, CONFIG)
    assert result["status"] == "no_match"
    assert [p.sku for p in result["alternatives"]] == ["BOL-FL-PL-200"]
