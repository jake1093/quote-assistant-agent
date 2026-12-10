"""Drives the Streamlit app end to end with a fake model."""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

from quote_agent import llm as llm_module
from quote_agent.models import EnquiryDetails


class FakeLLM:
    def extract(self, system, text, schema):
        return EnquiryDetails(product_type="removable", material="stainless steel",
                              quantity=12, postcode="3220")

    def write(self, system, text):
        return "Hi Sam, here is your quote."


@pytest.fixture(autouse=True)
def fake_model(monkeypatch):
    monkeypatch.setattr(llm_module, "get_llm", lambda: FakeLLM())
    monkeypatch.delenv("DEMO_PASSWORD", raising=False)


APP = str(Path(__file__).resolve().parents[1] / "app.py")


def test_quote_then_approve():
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    at.button[0].click().run()  # "Prepare quote"
    assert not at.exception
    assert any("Total inc GST" == m.label for m in at.metric)
    approve = next(b for b in at.button if b.label == "Approve")
    approve.click().run()
    assert any("Approved" in s.value for s in at.success)


def test_password_gate(monkeypatch):
    monkeypatch.setenv("DEMO_PASSWORD", "secret")
    at = AppTest.from_file(APP, default_timeout=30)
    at.run()
    assert at.text_input[0].label == "Demo password"
    assert not at.button  # form hidden until the password is entered
