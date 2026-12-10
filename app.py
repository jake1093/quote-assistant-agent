"""Streamlit web demo: enquiry -> quote -> human approval.

Settings come from environment variables (Hugging Face Space secrets, or .env locally):
  ANTHROPIC_API_KEY  required for the default provider
  DEMO_PASSWORD      optional; if set, visitors must enter it first
  DAILY_LIMIT        optional; max enquiries per day across all visitors (default 30)
"""

from __future__ import annotations

import hmac
import os
import uuid
from datetime import date

import streamlit as st
from langgraph.types import Command

from quote_agent.cli import SAMPLE
from quote_agent.graph import build_graph
from quote_agent.llm import LLMError, get_llm

st.set_page_config(page_title="Quote Assistant Agent", page_icon="🧾", layout="centered")


@st.cache_resource
def usage_counter() -> dict:
    """Shared across all visitors for as long as the server runs."""
    return {"day": date.today(), "count": 0}


def within_daily_limit() -> bool:
    counter = usage_counter()
    if counter["day"] != date.today():
        counter.update(day=date.today(), count=0)
    return counter["count"] < int(os.getenv("DAILY_LIMIT", "30"))


def password_ok() -> bool:
    expected = os.getenv("DEMO_PASSWORD")
    if not expected or st.session_state.get("authed"):
        return True
    entered = st.text_input("Demo password", type="password")
    if entered and hmac.compare_digest(entered, expected):
        st.session_state.authed = True
        st.rerun()
    elif entered:
        st.error("Wrong password.")
    return False


def reset() -> None:
    for key in ("app", "config", "result", "final"):
        st.session_state.pop(key, None)


st.title("🧾 Quote Assistant Agent")
st.caption("Paste a customer enquiry. The agent extracts the details, prices the order and drafts a reply. "
           "Nothing is sent until a person approves it.")

if not password_ok():
    st.stop()

with st.form("enquiry"):
    enquiry = st.text_area("Customer enquiry", value=SAMPLE, height=120)
    submitted = st.form_submit_button("Prepare quote", type="primary")

if submitted:
    reset()
    if not within_daily_limit():
        st.warning("The demo's daily limit has been reached. Please try again tomorrow.")
        st.stop()
    usage_counter()["count"] += 1
    app = build_graph(get_llm())
    config = {"configurable": {"thread_id": str(uuid.uuid4())}}
    with st.spinner("Reading the enquiry and preparing a quote..."):
        try:
            st.session_state.result = app.invoke({"enquiry": enquiry.strip()}, config)
        except LLMError as err:
            st.error(f"The model couldn't complete this request: {err}")
            st.stop()
    st.session_state.app, st.session_state.config = app, config

result = st.session_state.get("result")
if not result:
    st.stop()

with st.expander("What the agent understood", expanded=False):
    st.json(result["details"].model_dump(exclude_none=True))

if "__interrupt__" not in result:
    label = {"needs_info": "More information needed", "no_match": "No matching product"}[result["status"]]
    st.info(f"**{label}.** Suggested reply to the customer:")
    st.text_area("Draft reply", value=result["draft"], height=220, disabled=True)
    st.stop()

quote = result["quote"]
st.subheader("Quote for review")
st.write(f"**{quote.line.quantity} × {quote.line.name}** (`{quote.line.sku}`) at ${quote.line.unit_price:,.2f} each")
cols = st.columns(4)
cols[0].metric("Items", f"${quote.line.line_total:,.2f}")
cols[1].metric(f"Discount ({quote.discount_rate:.0%})", f"-${quote.discount:,.2f}")
cols[2].metric("Delivery", f"${quote.delivery:,.2f}")
cols[3].metric("Total inc GST", f"${quote.total:,.2f}")
(st.success if quote.deadline_ok is not False else st.warning)(quote.deadline_note)

final = st.session_state.get("final")
if final:
    if final["status"] == "approved":
        st.success("Approved. (Sending is not connected in this demo, so nothing was emailed.)")
    else:
        st.warning(f"Rejected. {final.get('reviewer_notes') or ''}")
    st.text_area("Final email", value=final["draft"], height=260, disabled=True)
    st.stop()

draft = st.text_area("Draft email (you can edit it before approving)", value=result["draft"], height=260)
notes = st.text_input("Reviewer notes (optional)")
approve_col, reject_col = st.columns(2)
decision = None
if approve_col.button("Approve", type="primary", use_container_width=True):
    decision = True
if reject_col.button("Reject", use_container_width=True):
    decision = False
if decision is not None:
    st.session_state.final = st.session_state.app.invoke(
        Command(resume={"approved": decision, "draft": draft, "notes": notes}), st.session_state.config)
    st.rerun()
