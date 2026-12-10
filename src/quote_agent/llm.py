"""The only place that talks to a language model.

The rest of the app depends on the small `LLM` protocol below, so swapping
providers means adding one class here and changing LLM_PROVIDER, nothing else.

Providers today:
  anthropic - Claude through the Anthropic API (default)
  bedrock   - Claude through Amazon Bedrock, e.g. in ap-southeast-2 (same SDK)
Add later: an Ollama class for fully local models.
"""

from __future__ import annotations

import os
from typing import Protocol, TypeVar

import anthropic
from pydantic import BaseModel

T = TypeVar("T", bound=BaseModel)

DEFAULT_MODEL = "claude-opus-5-5"


class LLMError(RuntimeError):
    """The model didn't return a usable answer (refusal, truncation, bad output)."""


class LLM(Protocol):
    def extract(self, system: str, text: str, schema: type[T]) -> T:
        """Return `schema` filled in from `text`."""
        ...

    def write(self, system: str, text: str) -> str:
        """Return free text, e.g. an email draft."""
        ...


class ClaudeLLM:
    """Claude via the official Anthropic SDK (Anthropic API or Bedrock client)."""

    def __init__(self, client: anthropic.Anthropic | anthropic.AnthropicBedrockMantle,
                 model: str = DEFAULT_MODEL, effort: str = "medium") -> None:
        self.client = client
        self.model = model
        self.effort = effort

    def extract(self, system: str, text: str, schema: type[T]) -> T:
        response = self.client.messages.parse(
            model=self.model,
            max_tokens=16000,
            system=system,
            output_config={"effort": self.effort},
            messages=[{"role": "user", "content": text}],
            output_format=schema,
        )
        self._check(response)
        if response.parsed_output is None:
            raise LLMError("Model returned no structured output")
        return response.parsed_output

    def write(self, system: str, text: str) -> str:
        response = self.client.messages.create(
            model=self.model,
            max_tokens=16000,
            system=system,
            output_config={"effort": self.effort},
            messages=[{"role": "user", "content": text}],
        )
        self._check(response)
        return "".join(b.text for b in response.content if b.type == "text").strip()

    @staticmethod
    def _check(response) -> None:
        if response.stop_reason == "refusal":
            raise LLMError("The model declined this request")
        if response.stop_reason == "max_tokens":
            raise LLMError("The model's answer was cut off (max_tokens)")


def get_llm() -> LLM:
    """Build the model client from environment settings."""
    provider = os.getenv("LLM_PROVIDER", "anthropic").lower()
    model = os.getenv("LLM_MODEL", DEFAULT_MODEL)
    effort = os.getenv("LLM_EFFORT", "medium")
    if provider == "anthropic":
        # Credentials: `ant auth login`, or ANTHROPIC_API_KEY.
        return ClaudeLLM(anthropic.Anthropic(), model, effort)
    if provider == "bedrock":
        # Uses your normal AWS credentials. Bedrock model IDs take an "anthropic." prefix.
        region = os.getenv("AWS_REGION", "ap-southeast-2")
        bedrock_model = model if model.startswith("anthropic.") else f"anthropic.{model}"
        return ClaudeLLM(anthropic.AnthropicBedrockMantle(aws_region=region), bedrock_model, effort)
    raise ValueError(f"Unknown LLM_PROVIDER {provider!r}. Use 'anthropic' or 'bedrock'.")
