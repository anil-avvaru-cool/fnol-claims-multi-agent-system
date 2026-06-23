from __future__ import annotations

from datetime import date

import pytest

from agents.fnol_agent.agent import FNOLAgent, _DEFAULT_FRAUD_SCORE
from decision.orchestrator import route
from integrations.fraud_scoring.client import FraudScoreResponse
from integrations.policy_admin.client import CoverageExpired
from models.claim import ClaimAction, FraudTier
from tests.fakes.fake_feature_store import FakeFeatureStoreClient
from tests.fakes.fake_fraud_scoring import FakeFraudScoringClient
from tests.fakes.fake_policy_admin import FakePolicyAdminClient
from tests.fakes.fake_rag_client import FakeRagClient
from integrations.policy_admin.client import PolicyRecord
from integrations.feature_store.client import PolicyFeatures


# ---------------------------------------------------------------------------
# Fake Anthropic client — returns end_turn immediately; forces fallback path
# ---------------------------------------------------------------------------

class _FakeTextBlock:
    type = "text"

    def __init__(self, text: str) -> None:
        self.text = text


class _FakeResponse:
    stop_reason = "end_turn"

    def __init__(self) -> None:
        self.content = [_FakeTextBlock("Claim processed.")]


class _FakeMessages:
    def create(self, **kwargs) -> _FakeResponse:
        return _FakeResponse()


class FakeAnthropicClient:
    def __init__(self) -> None:
        self.messages = _FakeMessages()


# ---------------------------------------------------------------------------
# Shared test fixtures
# ---------------------------------------------------------------------------

_POLICY_NUMBER = "POL-12345"
_POLICY_ID = "pol-001"
_LOSS_DATE = "2026-06-01"  # 4 days before today (2026-06-05); delay well under 90 days


def _make_policy_record() -> PolicyRecord:
    return PolicyRecord(
        policy_id=_POLICY_ID,
        policy_number=_POLICY_NUMBER,
        holder_name="Jane Smith",
        effective_date=date(2024, 1, 1),
        expiry_date=date(2027, 1, 1),
        coverage_limits={"collision": 50_000.0, "comprehensive": 25_000.0},
        active=True,
    )


def _make_features(*, telematics_enrolled_but_missing: bool = False) -> PolicyFeatures:
    return PolicyFeatures(
        policy_id=_POLICY_ID,
        risk_score_at_issuance=0.2,
        policy_inception_days=365,
        telematics_available=True,
        telematics_enrolled_but_missing=telematics_enrolled_but_missing,
    )


def _raw_intake() -> dict:
    return {
        "policy_number": _POLICY_NUMBER,
        "loss_date": _LOSS_DATE,
        "loss_type": "collision",
        "incident_description": "Minor fender bender in parking lot.",
        "claimant_name": "Jane Smith",
        "claimant_contact": "jane@example.com",
        "state": "TX",
        "raw_intake": {},
    }


def _make_agent(
    policy_admin: FakePolicyAdminClient,
    feature_store: FakeFeatureStoreClient,
    fraud_scoring: FakeFraudScoringClient,
    rag_client: FakeRagClient | None = None,
) -> FNOLAgent:
    return FNOLAgent(
        policy_admin=policy_admin,
        feature_store=feature_store,
        rag_client=rag_client or FakeRagClient(),
        fraud_scoring=fraud_scoring,
        anthropic_client=FakeAnthropicClient(),
    )


# ---------------------------------------------------------------------------
# T11-1 Test 1: Happy path — valid policy, clean score → LOW → STP
# ---------------------------------------------------------------------------

def test_happy_path_returns_stp():
    policy = _make_policy_record()
    policy_admin = FakePolicyAdminClient(policies={_POLICY_NUMBER: policy})
    feature_store = FakeFeatureStoreClient(features={_POLICY_ID: _make_features()})
    fraud_scoring = FakeFraudScoringClient(
        response=FraudScoreResponse(score=0.10, shap_values={}, graph_context={})
    )

    agent = _make_agent(policy_admin, feature_store, fraud_scoring)
    enrichment = agent.run(_raw_intake())

    assert enrichment.fraud_score == pytest.approx(0.10)
    assert enrichment.coverage_validated is True
    assert enrichment.policy_id == _POLICY_ID

    decision = route(enrichment, FraudScoreResponse(score=enrichment.fraud_score, shap_values={}, graph_context={}))
    assert decision.action == ClaimAction.STP


# ---------------------------------------------------------------------------
# T11-1 Test 2: Coverage expired → CoverageExpired raised
# ---------------------------------------------------------------------------

def test_coverage_expired_raises():
    policy = _make_policy_record()
    policy_admin = FakePolicyAdminClient(
        policies={_POLICY_NUMBER: policy},
        coverage_expired={_POLICY_ID},
    )
    feature_store = FakeFeatureStoreClient(features={_POLICY_ID: _make_features()})
    fraud_scoring = FakeFraudScoringClient()

    agent = _make_agent(policy_admin, feature_store, fraud_scoring)

    with pytest.raises(CoverageExpired):
        agent.run(_raw_intake())


# ---------------------------------------------------------------------------
# T11-1 Test 3: Fraud scoring circuit open → claim proceeds with default MEDIUM score
# ---------------------------------------------------------------------------

def test_fraud_circuit_open_proceeds_with_default_score():
    policy = _make_policy_record()
    policy_admin = FakePolicyAdminClient(policies={_POLICY_NUMBER: policy})
    feature_store = FakeFeatureStoreClient(features={_POLICY_ID: _make_features()})
    fraud_scoring = FakeFraudScoringClient(circuit_open=True)

    agent = _make_agent(policy_admin, feature_store, fraud_scoring)
    enrichment = agent.run(_raw_intake())

    assert enrichment.fraud_score == pytest.approx(_DEFAULT_FRAUD_SCORE)
    assert enrichment.policy_id == _POLICY_ID


# ---------------------------------------------------------------------------
# T11-1 Test 4: telematics_enrolled_but_missing=True → tier escalated to HIGH+
# ---------------------------------------------------------------------------

def test_telematics_missing_escalates_tier():
    policy = _make_policy_record()
    policy_admin = FakePolicyAdminClient(policies={_POLICY_NUMBER: policy})
    feature_store = FakeFeatureStoreClient(
        features={_POLICY_ID: _make_features(telematics_enrolled_but_missing=True)}
    )
    # Low raw fraud score — without business rules this would be STP
    fraud_scoring = FakeFraudScoringClient(
        response=FraudScoreResponse(score=0.10, shap_values={}, graph_context={})
    )

    agent = _make_agent(policy_admin, feature_store, fraud_scoring)
    enrichment = agent.run(_raw_intake())

    assert enrichment.telematics_enrolled_but_missing is True

    decision = route(
        enrichment,
        FraudScoreResponse(score=enrichment.fraud_score, shap_values={}, graph_context={}),
    )
    assert decision.tier in (FraudTier.HIGH, FraudTier.EXTREME)
