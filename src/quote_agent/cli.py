"""Command-line demo: paste an enquiry, review the draft quote, approve or reject it."""

from __future__ import annotations

import sys
import uuid

from langgraph.types import Command

from .graph import build_graph
from .llm import LLMError, get_llm

SAMPLE = ("Hi, we need 12 removable stainless steel bollards for a car park in Geelong (3220). "
          "Can you get them to us by the end of March? Thanks, Sam from Bayside Property")


def main() -> int:
    print("Paste a customer enquiry and press Enter (or press Enter for a sample):")
    enquiry = input("> ").strip() or SAMPLE
    if enquiry == SAMPLE:
        print(f"Using sample: {SAMPLE}\n")

    app = build_graph(get_llm())
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    try:
        result = app.invoke({"enquiry": enquiry}, config)
    except LLMError as err:
        print(f"Model error: {err}", file=sys.stderr)
        return 1

    if "__interrupt__" not in result:
        label = {"needs_info": "More information needed", "no_match": "No matching product"}[result["status"]]
        print(f"--- {label}. Suggested reply: ---\n{result['draft']}")
        return 0

    quote = result["quote"]
    print(f"--- Quote for review ---\n{quote.line.quantity} x {quote.line.name} ({quote.line.sku})")
    print(f"Discount {quote.discount_rate:.0%}: -${quote.discount:,.2f} | Delivery ${quote.delivery:,.2f} | "
          f"GST ${quote.gst:,.2f} | Total ${quote.total:,.2f} inc GST")
    print(f"{quote.deadline_note}\n\n--- Draft email ---\n{result['draft']}\n")

    answer = input("Approve and send? [y/n] ").strip().lower()
    notes = "" if answer == "y" else input("Reason (optional): ").strip()
    final = app.invoke(Command(resume={"approved": answer == "y", "notes": notes}), config)
    print(f"Status: {final['status']}. (Sending email is not wired up yet; nothing was sent.)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
