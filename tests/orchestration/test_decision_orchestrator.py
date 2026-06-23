from __future__ import annotations

from datetime import date, datetime

import pytest

from decision.orchestrator import _score_to_tier, route
from decision.rules import apply_business_rules
from decision.state_compliance import apply_state_constraints
from integrations.fraud_scoring.client import FraudScoreResponse
from models.claim import ClaimAction, ClaimEnrichment, FraudTier


def _make_claim(**overrides) -> ClaimEnrichment:
    defaults: dict = dict(
        claim_id="test-claim-001",
        policy_number="POL-001",
        policy_id="pol-001",
        loss_date=date(2026, 1, 1),
        loss_type="collision",
        incident_description="Minor fender bender",
        claimant_name="Alice Smith",
        claimant_contact="alice@example.com",
        reported_at=datetime(2026, 1, 5),
        state="OH",
        risk_score_at_issuance=0.3,
        policy_inception_days=180,
        telematics_available=True,
        telematics_enrolled_but_missing=False,
        reporting_delay_days=4,
    )
    defaults.update(overrides)
    return ClaimEnrichment(**defaults)


def _make_score(score: float) -> FraudScoreResponse:
    return FraudScoreResponse(score=score, shap_values={}, graph_context={})


class TestScoreToTier:
    def test_low_boundary(self):
        assert _score_to_tier(0.00) == FraudTier.LOW
        assert _score_to_tier(0.249) == FraudTier.LOW

    def test_medium_boundary(self):
        assert _score_to_tier(0.25) == FraudTier.MEDIUM
        assert _score_to_tier(0.549) == FraudTier.MEDIUM

    def test_high_boundary(self):
        assert _score_to_tier(0.55) == FraudTier.HIGH
        assert _score_to_tier(0.799) == FraudTier.HIGH

    def test_extreme_boundary(self):
        assert _score_to_tier(0.80) == FraudTier.EXTREME
        assert _score_to_tier(0.82) == FraudTier.EXTREME
        assert _score_to_tier(1.00) == FraudTier.EXTREME


class TestBusinessRules:
    def test_recent_policy_escalates_low_to_high(self):
        claim = _make_claim(policy_inception_days=15)
        assert apply_business_rules(FraudTier.LOW, claim) == FraudTier.HIGH

    def test_telematics_missing_escalates_to_high(self):
        claim = _make_claim(telematics_enrolled_but_missing=True)
        assert apply_business_rules(FraudTier.MEDIUM, claim) == FraudTier.HIGH

    def test_long_reporting_delay_escalates_to_high(self):
        claim = _make_claim(reporting_delay_days=95)
        assert apply_business_rules(FraudTier.LOW, claim) == FraudTier.HIGH

    def test_no_rule_triggered_leaves_tier_unchanged(self):
        claim = _make_claim()
        assert apply_business_rules(FraudTier.LOW, claim) == FraudTier.LOW
        assert apply_business_rules(FraudTier.MEDIUM, claim) == FraudTier.MEDIUM

    def test_rules_never_de_escalate(self):
        claim = _make_claim(policy_inception_days=15)
        assert apply_business_rules(FraudTier.EXTREME, claim) == FraudTier.EXTREME


class TestStateCompliance:
    def test_extreme_in_restricted_state_remapped_to_high(self):
        assert apply_state_constraints(FraudTier.EXTREME, "CA") == FraudTier.HIGH
        assert apply_state_constraints(FraudTier.EXTREME, "NY") == FraudTier.HIGH
        assert apply_state_constraints(FraudTier.EXTREME, "MA") == FraudTier.HIGH
        assert apply_state_constraints(FraudTier.EXTREME, "TX") == FraudTier.HIGH
        assert apply_state_constraints(FraudTier.EXTREME, "FL") == FraudTier.HIGH

    def test_extreme_in_unrestricted_state_unchanged(self):
        assert apply_state_constraints(FraudTier.EXTREME, "OH") == FraudTier.EXTREME

    def test_lower_tiers_unaffected_in_restricted_state(self):
        assert apply_state_constraints(FraudTier.HIGH, "CA") == FraudTier.HIGH
        assert apply_state_constraints(FraudTier.MEDIUM, "NY") == FraudTier.MEDIUM
        assert apply_state_constraints(FraudTier.LOW, "CA") == FraudTier.LOW

    def test_state_code_case_insensitive(self):
        assert apply_state_constraints(FraudTier.EXTREME, "ca") == FraudTier.HIGH


class TestRoute:
    def test_score_082_extreme_regardless_of_business_rules(self):
        # T11-3: Score 0.82 → EXTREME; clean claim has no escalation triggers
        claim = _make_claim(state="OH")
        decision = route(claim, _make_score(0.82))
        assert decision.tier == FraudTier.EXTREME
        assert decision.action == ClaimAction.PAY_HOLD

    def test_recent_policy_escalates_from_low_to_high(self):
        # T11-3: policy_inception_days=15, score 0.20 → LOW escalated to HIGH
        claim = _make_claim(policy_inception_days=15, state="OH")
        decision = route(claim, _make_score(0.20))
        assert decision.tier == FraudTier.HIGH
        assert decision.action == ClaimAction.SIU_REFERRAL

    def test_doi_restricted_state_remaps_pay_hold(self):
        # T11-3: DOI-restricted state + EXTREME → HIGH (SIU_REFERRAL)
        claim = _make_claim(state="CA")
        decision = route(claim, _make_score(0.82))
        assert decision.tier == FraudTier.HIGH
        assert decision.action == ClaimAction.SIU_REFERRAL

    def test_low_score_clean_claim_stp(self):
        claim = _make_claim(state="OH")
        decision = route(claim, _make_score(0.10))
        assert decision.tier == FraudTier.LOW
        assert decision.action == ClaimAction.STP

    def test_medium_score_evidence_request(self):
        claim = _make_claim(state="OH")
        decision = route(claim, _make_score(0.40))
        assert decision.tier == FraudTier.MEDIUM
        assert decision.action == ClaimAction.EVIDENCE_REQUEST

    def test_decision_carries_claim_id(self):
        claim = _make_claim(claim_id="my-claim-id", state="OH")
        decision = route(claim, _make_score(0.10))
        assert decision.claim_id == "my-claim-id"

    def test_reason_contains_raw_score(self):
        claim = _make_claim(state="OH")
        decision = route(claim, _make_score(0.82))
        assert "0.8200" in decision.reason
