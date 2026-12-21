"""Tests for DualModeLLMClient offline fallback."""

import pytest
from pydantic import BaseModel

from app.llm_client import DualModeLLMClient


class _SampleOut(BaseModel):
    action: str
    reason: str


@pytest.mark.asyncio
async def test_llm_client_falls_back_cleanly_without_key() -> None:
    client = DualModeLLMClient()
    result, mode, tokens = await client.generate_structured(
        system_prompt="test",
        user_prompt="test",
        response_model=_SampleOut,
        fallback_fn=lambda: _SampleOut(action="stop_line", reason="Deterministic fallback"),
    )
    assert mode == "OFFLINE"
    assert tokens == 0
    assert result.action == "stop_line"
