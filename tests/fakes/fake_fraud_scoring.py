from __future__ import annotations

from integrations.fraud_scoring.client import CircuitOpenError, FraudScoreResponse
from models.claim import ClaimEnrichment


class FakeFraudScoringClient:
    def __init__(
        self,
        response: FraudScoreResponse | None = None,
        *,
        circuit_open: bool = False,
    ) -> None:
        self._response = response or FraudScoreResponse(
            score=0.1, shap_values={}, graph_context={}
        )
        self._circuit_open = circuit_open
        self.sync_calls: list[ClaimEnrichment] = []
        self.async_calls: list[ClaimEnrichment] = []

    def score_sync(self, claim: ClaimEnrichment) -> FraudScoreResponse:
        if self._circuit_open:
            raise CircuitOpenError("Circuit open (simulated)")
        self.sync_calls.append(claim)
        return self._response

    async def score_async(self, claim: ClaimEnrichment) -> None:
        self.async_calls.append(claim)
