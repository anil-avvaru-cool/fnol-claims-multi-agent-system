from __future__ import annotations

from fastapi import FastAPI
from fastapi.responses import JSONResponse

from agents.fnol_agent.agent import FNOLAgent
from agents.fnol_agent.rag_client import RagClient
from api.schemas import ClaimResponse
from decision.orchestrator import route
from integrations.feature_store.client import FeatureStoreClient
from integrations.fraud_scoring.client import FraudScoreResponse, FraudScoringClient
from integrations.policy_admin.client import CoverageExpired, PolicyAdminClient, PolicyNotFound
from models.claim import ClaimIntake

_policy_admin = PolicyAdminClient()
_feature_store = FeatureStoreClient()
_rag_client = RagClient()
_fraud_scoring = FraudScoringClient()
_agent = FNOLAgent(
    policy_admin=_policy_admin,
    feature_store=_feature_store,
    rag_client=_rag_client,
    fraud_scoring=_fraud_scoring,
)

app = FastAPI(title="FNOL Claims Multi-Agent System", version="2026-Q2")


@app.exception_handler(PolicyNotFound)
async def _policy_not_found(request, exc: PolicyNotFound) -> JSONResponse:
    return JSONResponse(status_code=404, content={"detail": str(exc)})


@app.exception_handler(CoverageExpired)
async def _coverage_expired(request, exc: CoverageExpired) -> JSONResponse:
    return JSONResponse(status_code=422, content={"detail": str(exc)})


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}


@app.post("/claims", response_model=ClaimResponse)
def submit_claim(intake: ClaimIntake) -> ClaimResponse:
    enrichment = _agent.run(intake.model_dump())
    fraud_score = FraudScoreResponse(
        score=enrichment.fraud_score if enrichment.fraud_score is not None else 0.0,
        shap_values=enrichment.fraud_shap_values,
        graph_context=enrichment.fraud_graph_context,
    )
    decision = route(enrichment, fraud_score)
    return ClaimResponse(enrichment=enrichment, decision=decision)
