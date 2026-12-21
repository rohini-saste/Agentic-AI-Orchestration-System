"""Dual-mode LLM and Embedding client (NVIDIA NIM + deterministic Offline fallback).

Both modes share the exact same interface with timeouts, retries, and
Pydantic structured JSON output validation.
"""

from __future__ import annotations

import json
import logging
import re
from typing import Callable, TypeVar

import httpx
import numpy as np
from pydantic import BaseModel, ValidationError

from app.config import settings

logger = logging.getLogger("factorymind.llm")

T = TypeVar("T", bound=BaseModel)


class DualModeLLMClient:
    """Unified client supporting NVIDIA NIM hosted endpoints and Offline fallback."""

    def __init__(self) -> None:
        self._api_key = (settings.nvidia_api_key or "").strip()
        self._base_url = settings.nvidia_base_url.rstrip("/")
        self._model = settings.nvidia_nemotron_model
        self._embed_model = settings.nvidia_embedding_model
        self._timeout = settings.llm_timeout_seconds
        self._max_retries = settings.llm_max_retries
        self._last_mode: str = "NVIDIA_NIM" if settings.has_nvidia_key else "OFFLINE"
        self._last_error: str | None = None
        self.total_tokens: int = 0
        self.total_calls: int = 0

    @property
    def active_mode(self) -> str:
        """Return current effective mode: 'NVIDIA_NIM' or 'OFFLINE'."""
        return self._last_mode

    @property
    def model_name(self) -> str:
        """Return active model identifier."""
        return self._model if self._last_mode == "NVIDIA_NIM" else "deterministic-rule-reasoner-v1"

    def _headers(self) -> dict[str, str]:
        return {
            "Authorization": f"Bearer {self._api_key}",
            "Content-Type": "application/json",
        }

    @staticmethod
    def _extract_json_block(text: str) -> str:
        """Strip optional markdown code fences from LLM output."""
        cleaned = text.strip()
        fence_match = re.search(r"```(?:json)?\s*([\s\S]*?)```", cleaned, re.IGNORECASE)
        if fence_match:
            return fence_match.group(1).strip()
        # Fallback: locate outermost JSON object
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1 and end > start:
            return cleaned[start : end + 1]
        return cleaned

    async def generate_structured(
        self,
        system_prompt: str,
        user_prompt: str,
        response_model: type[T],
        fallback_fn: Callable[[], T],
        temperature: float = 0.2,
    ) -> tuple[T, str, int]:
        """Generate a Pydantic-validated structured output.

        Tries NVIDIA NIM (Nemotron) when configured; automatically falls back
        to deterministic ``fallback_fn()`` if no key is set or any call fails.
        Returns ``(result_model, mode_used, tokens_used)``.
        """
        self.total_calls += 1
        if not settings.has_nvidia_key:
            self._last_mode = "OFFLINE"
            return fallback_fn(), "OFFLINE", 0

        schema_json = json.dumps(response_model.model_json_schema(), indent=2)
        augmented_system = (
            f"{system_prompt}\n\n"
            "You MUST respond with valid JSON ONLY (no prose, no markdown outside JSON) "
            f"conforming to this JSON Schema:\n{schema_json}"
        )

        payload = {
            "model": self._model,
            "messages": [
                {"role": "system", "content": augmented_system},
                {"role": "user", "content": user_prompt},
            ],
            "temperature": temperature,
            "max_tokens": 1024,
        }

        last_exc: Exception | None = None
        for attempt in range(1, self._max_retries + 2):
            try:
                async with httpx.AsyncClient(timeout=self._timeout) as client:
                    resp = await client.post(
                        f"{self._base_url}/chat/completions",
                        headers=self._headers(),
                        json=payload,
                    )
                    resp.raise_for_status()
                    data = resp.json()

                content = data["choices"][0]["message"]["content"]
                tokens = int(data.get("usage", {}).get("total_tokens", 0))
                self.total_tokens += tokens

                raw_json = self._extract_json_block(content)
                validated = response_model.model_validate_json(raw_json)
                self._last_mode = "NVIDIA_NIM"
                self._last_error = None
                return validated, "NVIDIA_NIM", tokens
            except (httpx.HTTPError, KeyError, IndexError, ValidationError, ValueError) as exc:
                last_exc = exc
                logger.warning(
                    "NVIDIA NIM call attempt %d/%d failed (%s); %s",
                    attempt,
                    self._max_retries + 1,
                    type(exc).__name__,
                    "retrying..." if attempt <= self._max_retries else "falling back to OFFLINE mode",
                )

        self._last_mode = "OFFLINE"
        self._last_error = str(last_exc) if last_exc else "Unknown NIM error"
        return fallback_fn(), "OFFLINE", 0

    async def embed_texts(
        self,
        texts: list[str],
        input_type: str = "passage",
    ) -> tuple[np.ndarray | None, str]:
        """Compute embeddings via NVIDIA NIM; returns (None, 'OFFLINE') on fallback."""
        if not settings.has_nvidia_key or not texts:
            return None, "OFFLINE"

        payload = {
            "model": self._embed_model,
            "input": texts,
            "encoding_format": "float",
            "input_type": input_type,
        }

        try:
            async with httpx.AsyncClient(timeout=self._timeout) as client:
                resp = await client.post(
                    f"{self._base_url}/embeddings",
                    headers=self._headers(),
                    json=payload,
                )
                resp.raise_for_status()
                data = resp.json()
            vectors = [item["embedding"] for item in data["data"]]
            arr = np.asarray(vectors, dtype=np.float32)
            norms = np.linalg.norm(arr, axis=1, keepdims=True)
            norms[norms == 0] = 1.0
            return arr / norms, "NVIDIA_NIM"
        except Exception as exc:
            logger.warning("NVIDIA Embedding API failed (%s); using local TF-IDF fallback", exc)
            return None, "OFFLINE"


llm_client = DualModeLLMClient()
