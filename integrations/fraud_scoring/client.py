from __future__ import annotations

import asyncio
import time

import httpx
from pydantic import BaseModel

from config.settings import settings
from models.claim import ClaimEnrichment


class FraudScoreResponse(BaseModel):
    score: float
    shap_values: dict[str, float]
    graph_context: dict


class CircuitOpenError(Exception):
    pass


class FraudScoringClient:
    _MAX_RETRIES = 3
    _CIRCUIT_THRESHOLD = 3
    _BACKOFF_BASE_S = 0.1

    def __init__(self, base_url: str | None = None, timeout_ms: int | None = None):
        self._base_url = (base_url or settings.FRAUD_SCORING_URL).rstrip("/")
        self._timeout_s = (
            timeout_ms if timeout_ms is not None else settings.FRAUD_SCORE_SYNC_TIMEOUT_MS
        ) / 1000
        self._consecutive_failures = 0

    def _check_circuit(self) -> None:
        if self._consecutive_failures >= self._CIRCUIT_THRESHOLD:
            raise CircuitOpenError(
                f"Fraud scoring circuit open after {self._consecutive_failures} consecutive failures"
            )

    def score_sync(self, claim: ClaimEnrichment) -> FraudScoreResponse:
        self._check_circuit()
        payload = claim.model_dump(mode="json")
        last_error: Exception = RuntimeError("Fraud scoring failed after all retries")

        for attempt in range(self._MAX_RETRIES):
            try:
                with httpx.Client(timeout=self._timeout_s) as client:
                    response = client.post(f"{self._base_url}/score", json=payload)

                if response.status_code < 500:
                    self._consecutive_failures = 0
                    response.raise_for_status()
                    return FraudScoreResponse(**response.json())

                last_error = RuntimeError(f"HTTP {response.status_code}")

            except httpx.TimeoutException as exc:
                last_error = exc

            if attempt < self._MAX_RETRIES - 1:
                time.sleep(self._BACKOFF_BASE_S * (2**attempt))

        self._consecutive_failures += 1
        raise last_error

    async def score_async(self, claim: ClaimEnrichment) -> None:
        payload = claim.model_dump(mode="json")
        try:
            async with httpx.AsyncClient() as client:
                await client.post(f"{self._base_url}/score/async", json=payload)
        except Exception:
            pass
