from __future__ import annotations

from config.settings import settings
from integrations.fraud_scoring.client import FraudScoreResponse
from models.claim import ClaimAction, ClaimDecision, ClaimEnrichment, FraudTier
from decision.rules import apply_business_rules
from decision.state_compliance import apply_state_constraints

_TIER_TO_ACTION: dict[FraudTier, ClaimAction] = {
    FraudTier.LOW: ClaimAction.STP,
    FraudTier.MEDIUM: ClaimAction.EVIDENCE_REQUEST,
    FraudTier.HIGH: ClaimAction.SIU_REFERRAL,
    FraudTier.EXTREME: ClaimAction.PAY_HOLD,
}


def _score_to_tier(score: float) -> FraudTier:
    if score < settings.FRAUD_TIER_LOW_MAX:
        return FraudTier.LOW
    if score < settings.FRAUD_TIER_MEDIUM_MAX:
        return FraudTier.MEDIUM
    if score < settings.FRAUD_TIER_HIGH_MAX:
        return FraudTier.HIGH
    return FraudTier.EXTREME


def route(claim: ClaimEnrichment, score: FraudScoreResponse) -> ClaimDecision:
    tier = _score_to_tier(score.score)
    tier = apply_business_rules(tier, claim)
    tier = apply_state_constraints(tier, claim.state)
    action = _TIER_TO_ACTION[tier]
    reason = (
        f"Fraud tier {tier.value} assigned from raw score {score.score:.4f} "
        "after business rule and state compliance adjustments"
    )
    return ClaimDecision(
        claim_id=claim.claim_id,
        tier=tier,
        action=action,
        reason=reason,
    )
