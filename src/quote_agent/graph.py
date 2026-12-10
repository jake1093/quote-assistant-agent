"""The quote workflow as a LangGraph graph.

    extract -> (missing info?) -> clarify -> END
            -> match -> (no product?) -> no_match -> END
                     -> price -> draft -> approve (pauses for a human) -> END

The model does the language work (reading the enquiry, writing emails).
Plain Python does everything that must be exact (products, prices, dates).
"""

from __future__ import annotations

import json
from datetime import date
from typing import Literal, TypedDict

from langgraph.checkpoint.memory import InMemorySaver
from langgraph.graph import END, START, StateGraph
from langgraph.types import interrupt

from .catalogue import find_products
from .llm import LLM
from .models import REQUIRED_FIELDS, EnquiryDetails, Product, Quote
from .pricing import build_quote, state_for_postcode

COMPANY = "Example Bollards Co."

EXTRACT_PROMPT = """You read customer enquiries for a bollard supplier and pull out the order details.
Only fill a field when the customer actually said it. Leave it null otherwise; never guess.
Convert deadlines to ISO dates using today's date: {today}. Postcodes are Australian, 4 digits."""

CLARIFY_PROMPT = f"""You write short, friendly emails for {COMPANY}, a bollard supplier.
The customer's enquiry is missing details needed to quote. Ask only for the missing details,
in one short email. Plain text, no subject line, sign off as "The {COMPANY} team"."""

QUOTE_PROMPT = f"""You write short, friendly quote emails for {COMPANY}, a bollard supplier.
Use exactly the figures in the quote data; don't change or add any prices, dates or products.
If the deadline can't be met, say so plainly and offer to discuss options.
Plain text, no subject line, under 180 words, sign off as "The {COMPANY} team"."""

NO_MATCH_PROMPT = f"""You write short, friendly emails for {COMPANY}, a bollard supplier.
We don't stock a product matching this enquiry. Say so briefly, list the closest options given,
and offer to help. Plain text, no subject line, sign off as "The {COMPANY} team"."""


class QuoteState(TypedDict, total=False):
    enquiry: str
    details: EnquiryDetails
    missing: list[str]
    product: Product
    alternatives: list[Product]
    quote: Quote
    draft: str
    status: Literal["needs_info", "no_match", "approved", "rejected"]
    reviewer_notes: str


def build_graph(llm: LLM, today: date | None = None, checkpointer=None):
    today = today or date.today()

    def extract(state: QuoteState) -> QuoteState:
        details = llm.extract(EXTRACT_PROMPT.format(today=today.isoformat()), state["enquiry"], EnquiryDetails)
        missing = [f for f in REQUIRED_FIELDS if getattr(details, f) in (None, "")]
        if details.postcode and "postcode" not in missing:
            try:
                state_for_postcode(details.postcode)
            except ValueError:
                missing.append("postcode")
        return {"details": details, "missing": missing}

    def clarify(state: QuoteState) -> QuoteState:
        prompt = (f"Enquiry:\n{state['enquiry']}\n\n"
                  f"Missing details: {', '.join(state['missing'])}")
        return {"draft": llm.write(CLARIFY_PROMPT, prompt), "status": "needs_info"}

    def match(state: QuoteState) -> QuoteState:
        matches = find_products(state["details"])
        if matches:
            return {"product": matches[0], "alternatives": matches[1:3]}
        # Nothing exact: offer other products of the same type, ignoring material/install.
        loose = find_products(EnquiryDetails(product_type=state["details"].product_type))
        return {"alternatives": loose[:3]}

    def no_match(state: QuoteState) -> QuoteState:
        options = [p.model_dump() for p in state.get("alternatives", [])]
        prompt = f"Enquiry:\n{state['enquiry']}\n\nClosest options:\n{json.dumps(options, indent=2)}"
        return {"draft": llm.write(NO_MATCH_PROMPT, prompt), "status": "no_match"}

    def price(state: QuoteState) -> QuoteState:
        d = state["details"]
        return {"quote": build_quote(state["product"], d.quantity, d.postcode, d.needed_by, today)}

    def draft(state: QuoteState) -> QuoteState:
        prompt = (f"Enquiry:\n{state['enquiry']}\n\n"
                  f"Quote data (AUD, GST shown separately):\n{state['quote'].model_dump_json(indent=2)}")
        return {"draft": llm.write(QUOTE_PROMPT, prompt)}

    def approve(state: QuoteState) -> QuoteState:
        # Pause here. A person reviews the quote and draft, then resumes the graph with
        # {"approved": bool, "draft": optional edited text, "notes": optional reason}.
        decision = interrupt({"quote": state["quote"].model_dump(), "draft": state["draft"]})
        return {
            "status": "approved" if decision.get("approved") else "rejected",
            "draft": decision.get("draft") or state["draft"],
            "reviewer_notes": decision.get("notes", ""),
        }

    def after_extract(state: QuoteState) -> str:
        return "clarify" if state["missing"] else "match"

    def after_match(state: QuoteState) -> str:
        return "price" if state.get("product") else "no_match"

    graph = StateGraph(QuoteState)
    for name, node in [("extract", extract), ("clarify", clarify), ("match", match), ("no_match", no_match),
                       ("price", price), ("draft", draft), ("approve", approve)]:
        graph.add_node(name, node)
    graph.add_edge(START, "extract")
    graph.add_conditional_edges("extract", after_extract, ["clarify", "match"])
    graph.add_conditional_edges("match", after_match, ["price", "no_match"])
    graph.add_edge("price", "draft")
    graph.add_edge("draft", "approve")
    graph.add_edge("clarify", END)
    graph.add_edge("no_match", END)
    graph.add_edge("approve", END)
    # A checkpointer is required so the graph can pause at `approve` and resume later.
    return graph.compile(checkpointer=checkpointer or InMemorySaver())
