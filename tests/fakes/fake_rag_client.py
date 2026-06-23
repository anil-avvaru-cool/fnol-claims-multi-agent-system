from __future__ import annotations

from agents.fnol_agent.rag_client import RagResponse


class FakeRagClient:
    def __init__(self, response: RagResponse | None = None) -> None:
        self._response = response or RagResponse(
            answer="Policy covers comprehensive and collision damage.",
            source_documents=[],
            confidence=0.9,
        )
        self.queries: list[tuple[str, str]] = []

    def query(self, question: str, policy_id: str) -> RagResponse:
        self.queries.append((question, policy_id))
        return self._response
