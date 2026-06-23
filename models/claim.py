from __future__ import annotations

import uuid
from datetime import date, datetime
from enum import Enum
from typing import Optional

from pydantic import BaseModel, Field


class FraudTier(str, Enum):
    LOW = "LOW"
    MEDIUM = "MEDIUM"
    HIGH = "HIGH"
    EXTREME = "EXTREME"


class ClaimAction(str, Enum):
    STP = "STP"
    EVIDENCE_REQUEST = "EVIDENCE_REQUEST"
    SIU_REFERRAL = "SIU_REFERRAL"
    PAY_HOLD = "PAY_HOLD"


class ClaimStatus(str, Enum):
    INTAKE = "INTAKE"
    ENRICHED = "ENRICHED"
    DECISION_MADE = "DECISION_MADE"
    PENDING_EVIDENCE = "PENDING_EVIDENCE"
    REFERRED_TO_SIU = "REFERRED_TO_SIU"
    PAY_HOLD = "PAY_HOLD"
    SETTLED = "SETTLED"
    CLOSED = "CLOSED"


class ClaimIntake(BaseModel):
    claim_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    policy_number: str
    loss_date: date
    loss_type: str
    incident_description: str
    claimant_name: str
    claimant_contact: str
    reported_at: datetime = Field(default_factory=datetime.utcnow)
    state: str  # two-letter US state code
    raw_intake: dict = Field(default_factory=dict)


class ClaimEnrichment(BaseModel):
    # Core intake fields
    claim_id: str
    policy_number: str
    policy_id: str
    loss_date: date
    loss_type: str
    incident_description: str
    claimant_name: str
    claimant_contact: str
    reported_at: datetime
    state: str

    # Feature store enrichment (DEC-010, DEC-003)
    risk_score_at_issuance: float
    policy_inception_days: int
    telematics_available: bool
    telematics_enrolled_but_missing: bool

    # Derived fields
    reporting_delay_days: int

    # Fraud scoring (populated after fraud_scoring.score_sync)
    fraud_score: Optional[float] = None
    fraud_shap_values: dict[str, float] = Field(default_factory=dict)
    fraud_graph_context: dict = Field(default_factory=dict)

    # LLM-generated narrative (populated by FNOL Agent)
    initial_narrative_summary: Optional[str] = None

    # Coverage validation result
    coverage_validated: bool = False
    coverage_limits: dict = Field(default_factory=dict)


class ClaimDecision(BaseModel):
    claim_id: str
    tier: FraudTier
    action: ClaimAction
    reason: str
    decided_at: datetime = Field(default_factory=datetime.utcnow)


class ClaimState(BaseModel):
    claim_id: str
    status: ClaimStatus
    tier: Optional[FraudTier] = None
    decision: Optional[ClaimDecision] = None
    created_at: datetime = Field(default_factory=datetime.utcnow)
    updated_at: datetime = Field(default_factory=datetime.utcnow)
