from __future__ import annotations

import uuid
from datetime import datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field

from models.claim import ClaimEnrichment


class SIUOutcome(str, Enum):
    FRAUD_CONFIRMED = "FRAUD_CONFIRMED"
    FRAUD_NOT_CONFIRMED = "FRAUD_NOT_CONFIRMED"
    INCONCLUSIVE = "INCONCLUSIVE"


class EvidenceItem(BaseModel):
    item_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    description: str
    priority: int
    source: str
    completed: bool = False


class SIUReferral(BaseModel):
    referral_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    claim_id: str
    case_id: str
    referred_at: datetime = Field(default_factory=datetime.utcnow)
    reason: str
    assigned_investigator_id: Optional[str] = None


class LabelRecord(BaseModel):
    label_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    claim_id: str
    outcome: SIUOutcome
    # Populated only when outcome == FRAUD_CONFIRMED (DEC-007)
    fraud_confirmed_at: Optional[datetime] = None
    investigator_id: str
    notes: str = ""
    labeled_at: datetime = Field(default_factory=datetime.utcnow)


class InvestigationCase(BaseModel):
    case_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    claim_id: str
    claim: ClaimEnrichment
    # Top 5 SHAP features from fraud scoring graph context
    top_shap_features: dict[str, float] = Field(default_factory=dict)
    graph_context: dict = Field(default_factory=dict)
    policy_history: list[dict] = Field(default_factory=list)
    prior_claims: list[dict] = Field(default_factory=list)
    # LLM-generated case narrative (populated by InvestigatorCopilot)
    narrative: str = ""
    evidence_checklist: list[EvidenceItem] = Field(default_factory=list)
    referral: Optional[SIUReferral] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
