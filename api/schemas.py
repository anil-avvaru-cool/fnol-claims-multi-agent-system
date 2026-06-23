from __future__ import annotations

from pydantic import BaseModel

from models.claim import ClaimDecision, ClaimEnrichment


class ClaimResponse(BaseModel):
    enrichment: ClaimEnrichment
    decision: ClaimDecision
