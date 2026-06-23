from __future__ import annotations

from models.claim import ClaimEnrichment, FraudTier
from config.settings import settings

_TIER_ORDER: dict[FraudTier, int] = {
    FraudTier.LOW: 0,
    FraudTier.MEDIUM: 1,
    FraudTier.HIGH: 2,
    FraudTier.EXTREME: 3,
}


def _escalate_to_at_least(current: FraudTier, minimum: FraudTier) -> FraudTier:
    return minimum if _TIER_ORDER[current] < _TIER_ORDER[minimum] else current


def apply_business_rules(tier: FraudTier, claim: ClaimEnrichment) -> FraudTier:
    """Applies escalation-only business rules. Never de-escalates."""
    if claim.policy_inception_days < settings.RECENT_POLICY_DAYS:
        tier = _escalate_to_at_least(tier, FraudTier.HIGH)
    if claim.telematics_enrolled_but_missing:
        tier = _escalate_to_at_least(tier, FraudTier.HIGH)
    if claim.reporting_delay_days > settings.LONG_REPORTING_DELAY_DAYS:
        tier = _escalate_to_at_least(tier, FraudTier.HIGH)
    return tier
