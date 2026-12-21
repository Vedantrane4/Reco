"""Deterministic fake model so CI needs no paid provider.

It records every prompt it receives, which later phases use to assert that no PII
canary ever reaches a model boundary. It does not interpret text: it always reports
that clarification is needed, so no behaviour can silently depend on it.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Protocol


class IntentModel(Protocol):
    async def classify(self, sanitised_text: str, context: dict[str, Any]) -> dict[str, Any]:
        ...


@dataclass
class FakeModel:
    prompts: list[str] = field(default_factory=list)

    async def classify(self, sanitised_text: str, context: dict[str, Any]) -> dict[str, Any]:
        self.prompts.append(sanitised_text)
        return {"intent": "unknown", "needs_clarification": True}
