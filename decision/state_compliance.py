from __future__ import annotations

from models.claim import FraudTier

# States where a payment hold requires prior written notice per DOI regulations.
# EXTREME (PAY_HOLD) is remapped to HIGH (SIU_REFERRAL) in these states to remain compliant.
_PAY_HOLD_RESTRICTED_STATES: frozenset[str] = frozenset({
    "CA",  # CA Ins Code §790.03 — 30-day prior notice required before hold
    "NY",  # NY Ins Law §2601 — advance written notice required
    "MA",  # 211 CMR 123 — payment hold triggers hearing right
    "TX",  # TX Ins Code §542 — prompt payment law; hold requires disclosure
    "FL",  # FL Stat §626.9541 — unfair claim settlement practices
})


def apply_state_constraints(tier: FraudTier, state: str) -> FraudTier:
    if tier is FraudTier.EXTREME and state.upper() in _PAY_HOLD_RESTRICTED_STATES:
        return FraudTier.HIGH
    return tier
