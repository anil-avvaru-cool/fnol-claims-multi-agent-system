from __future__ import annotations

import httpx
from pydantic import BaseModel

from config.settings import settings


class RagResponse(BaseModel):
    answer: str
    source_documents: list[str]
    confidence: float


class RagClient:
    def __init__(self, base_url: str | None = None):
        self._base_url = (base_url or settings.RAG_URL).rstrip("/")

    def query(self, question: str, policy_id: str) -> RagResponse:
        with httpx.Client() as client:
            response = client.post(
                f"{self._base_url}/query",
                json={"question": question, "policy_id": policy_id},
            )
        response.raise_for_status()
        return RagResponse(**response.json())
