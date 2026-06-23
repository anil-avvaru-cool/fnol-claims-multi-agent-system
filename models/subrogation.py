from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, Field


class LiabilityAssessment(BaseModel):
    claim_id: str
    at_fault_pct: float
    confidence: float
    evidence: list[str] = Field(default_factory=list)
    assessed_at: datetime = Field(default_factory=datetime.utcnow)


class RecoveryOpportunity(BaseModel):
    claim_id: str
    liability: LiabilityAssessment
    paid_amount: float
    # recovery_amount = paid_amount × at_fault_pct × confidence (T7-2)
    recovery_amount: float
    # True when recovery_amount > SUBROGATION_MIN_RECOVERY
    viable: bool
    created_at: datetime = Field(default_factory=datetime.utcnow)
