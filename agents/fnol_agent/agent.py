from __future__ import annotations

import asyncio
import json
import threading
from datetime import date, datetime
from typing import Any

import anthropic

from agents.fnol_agent.coverage_validator import CoverageValidator
from agents.fnol_agent.rag_client import RagClient
from integrations.feature_store.client import FeatureStoreTimeout, PolicyFeatures
from integrations.fraud_scoring.client import CircuitOpenError, FraudScoreResponse
from integrations.policy_admin.client import PolicyAdminClient, PolicyRecord
from models.claim import ClaimEnrichment, ClaimIntake

_DEFAULT_FRAUD_SCORE = 0.40

_TOOLS: list[dict] = [
    {
        "name": "get_policy",
        "description": "Fetch the policy record by policy number.",
        "input_schema": {
            "type": "object",
            "properties": {
                "policy_number": {
                    "type": "string",
                    "description": "The policy number from the intake form.",
                },
            },
            "required": ["policy_number"],
        },
    },
    {
        "name": "validate_coverage",
        "description": "Validate that the policy covers the given loss date and loss type.",
        "input_schema": {
            "type": "object",
            "properties": {
                "policy_id": {"type": "string"},
                "loss_date": {
                    "type": "string",
                    "description": "ISO-8601 date (YYYY-MM-DD).",
                },
                "loss_type": {"type": "string"},
            },
            "required": ["policy_id", "loss_date", "loss_type"],
        },
    },
    {
        "name": "get_policy_features",
        "description": "Retrieve risk features for a policy from the feature store.",
        "input_schema": {
            "type": "object",
            "properties": {
                "policy_id": {"type": "string"},
            },
            "required": ["policy_id"],
        },
    },
    {
        "name": "query_rag",
        "description": "Query the policy knowledge base for coverage context.",
        "input_schema": {
            "type": "object",
            "properties": {
                "question": {"type": "string"},
                "policy_id": {"type": "string"},
            },
            "required": ["question", "policy_id"],
        },
    },
    {
        "name": "score_fraud_sync",
        "description": (
            "Run synchronous fraud scoring. Requires get_policy and get_policy_features "
            "to have been called first."
        ),
        "input_schema": {
            "type": "object",
            "properties": {},
            "required": [],
        },
    },
]


class FNOLAgent:
    def __init__(
        self,
        policy_admin: PolicyAdminClient,
        feature_store: Any,
        rag_client: RagClient,
        fraud_scoring: Any,
        anthropic_client: anthropic.Anthropic | None = None,
    ) -> None:
        self._policy_admin = policy_admin
        self._coverage_validator = CoverageValidator(policy_admin)
        self._feature_store = feature_store
        self._rag_client = rag_client
        self._fraud_scoring = fraud_scoring
        self._anthropic = anthropic_client or anthropic.Anthropic()

    def run(self, raw_intake: dict) -> ClaimEnrichment:
        intake = ClaimIntake(**raw_intake)
        collected: dict[str, Any] = {}

        self._run_tool_loop(intake, collected)

        # Fallback: call any integration the LLM did not reach
        if "policy_record" not in collected:
            collected["policy_record"] = self._policy_admin.get_policy(intake.policy_number)

        policy_record: PolicyRecord = collected["policy_record"]

        if "coverage" not in collected:
            # CoverageExpired propagates out of run() intentionally
            collected["coverage"] = self._coverage_validator.validate(
                policy_record.policy_id, intake.loss_date, intake.loss_type
            )

        if "features" not in collected:
            try:
                collected["features"] = self._feature_store.get_policy_features(
                    policy_record.policy_id
                )
            except FeatureStoreTimeout:
                collected["features"] = PolicyFeatures(
                    policy_id=policy_record.policy_id,
                    risk_score_at_issuance=0.5,
                    policy_inception_days=0,
                    telematics_available=False,
                    telematics_enrolled_but_missing=False,
                )

        features: PolicyFeatures = collected["features"]
        coverage = collected["coverage"]
        reporting_delay_days = (datetime.utcnow().date() - intake.loss_date).days

        enrichment = ClaimEnrichment(
            claim_id=intake.claim_id,
            policy_number=intake.policy_number,
            policy_id=policy_record.policy_id,
            loss_date=intake.loss_date,
            loss_type=intake.loss_type,
            incident_description=intake.incident_description,
            claimant_name=intake.claimant_name,
            claimant_contact=intake.claimant_contact,
            reported_at=intake.reported_at,
            state=intake.state,
            risk_score_at_issuance=features.risk_score_at_issuance,
            policy_inception_days=features.policy_inception_days,
            telematics_available=features.telematics_available,
            telematics_enrolled_but_missing=features.telematics_enrolled_but_missing,
            reporting_delay_days=reporting_delay_days,
            coverage_validated=coverage.covered,
            coverage_limits=policy_record.coverage_limits,
            initial_narrative_summary=collected.get("narrative"),
        )

        fraud_response: FraudScoreResponse | None = collected.get("fraud_response")
        if fraud_response is None:
            try:
                fraud_response = self._fraud_scoring.score_sync(enrichment)
            except CircuitOpenError:
                fraud_response = None

        if fraud_response is not None:
            enrichment.fraud_score = fraud_response.score
            enrichment.fraud_shap_values = fraud_response.shap_values
            enrichment.fraud_graph_context = fraud_response.graph_context
        else:
            enrichment.fraud_score = _DEFAULT_FRAUD_SCORE

        threading.Thread(
            target=asyncio.run,
            args=(self._fraud_scoring.score_async(enrichment),),
            daemon=True,
        ).start()

        return enrichment

    def _run_tool_loop(self, intake: ClaimIntake, collected: dict[str, Any]) -> None:
        user_message = (
            f"Process this FNOL claim intake:\n"
            f"- Policy number: {intake.policy_number}\n"
            f"- Loss date: {intake.loss_date.isoformat()}\n"
            f"- Loss type: {intake.loss_type}\n"
            f"- Incident: {intake.incident_description}\n"
            f"- Claimant: {intake.claimant_name} ({intake.claimant_contact})\n"
            f"- State: {intake.state}\n\n"
            f"Use the available tools to fetch the policy record, validate coverage, "
            f"get risk features, query the knowledge base, and run fraud scoring. "
            f"When finished, provide a brief narrative summary of the claim."
        )
        messages: list[dict] = [{"role": "user", "content": user_message}]

        while True:
            response = self._anthropic.messages.create(
                model="claude-opus-4-8",
                max_tokens=4096,
                thinking={"type": "adaptive"},
                tools=_TOOLS,
                messages=messages,
            )

            for block in response.content:
                if getattr(block, "type", None) == "text" and getattr(block, "text", None):
                    collected["narrative"] = block.text

            messages.append({"role": "assistant", "content": response.content})

            if response.stop_reason == "end_turn":
                break

            if response.stop_reason != "tool_use":
                break

            tool_results = []
            for block in response.content:
                if getattr(block, "type", None) == "tool_use":
                    result = self._dispatch_tool(block.name, block.input, intake, collected)
                    tool_results.append({
                        "type": "tool_result",
                        "tool_use_id": block.id,
                        "content": json.dumps(result),
                    })
            messages.append({"role": "user", "content": tool_results})

    def _dispatch_tool(
        self,
        name: str,
        tool_input: dict,
        intake: ClaimIntake,
        collected: dict[str, Any],
    ) -> dict:
        if name == "get_policy":
            record = self._policy_admin.get_policy(tool_input["policy_number"])
            collected["policy_record"] = record
            return record.model_dump(mode="json")

        if name == "validate_coverage":
            loss_date = date.fromisoformat(tool_input["loss_date"])
            # CoverageExpired propagates out of the loop intentionally
            cov = self._coverage_validator.validate(
                tool_input["policy_id"],
                loss_date,
                tool_input.get("loss_type", intake.loss_type),
            )
            collected["coverage"] = cov
            return cov.model_dump(mode="json")

        if name == "get_policy_features":
            try:
                features = self._feature_store.get_policy_features(tool_input["policy_id"])
                collected["features"] = features
                return features.model_dump(mode="json")
            except FeatureStoreTimeout:
                features = PolicyFeatures(
                    policy_id=tool_input["policy_id"],
                    risk_score_at_issuance=0.5,
                    policy_inception_days=0,
                    telematics_available=False,
                    telematics_enrolled_but_missing=False,
                )
                collected["features"] = features
                return {"error": "timeout", "defaults_applied": True, **features.model_dump(mode="json")}

        if name == "query_rag":
            rag_resp = self._rag_client.query(tool_input["question"], tool_input["policy_id"])
            collected["rag_response"] = rag_resp
            return rag_resp.model_dump(mode="json")

        if name == "score_fraud_sync":
            policy_record = collected.get("policy_record")
            features = collected.get("features")
            if policy_record is None or features is None:
                return {"error": "prerequisites not met: call get_policy and get_policy_features first"}
            reporting_delay_days = (datetime.utcnow().date() - intake.loss_date).days
            coverage = collected.get("coverage")
            partial = ClaimEnrichment(
                claim_id=intake.claim_id,
                policy_number=intake.policy_number,
                policy_id=policy_record.policy_id,
                loss_date=intake.loss_date,
                loss_type=intake.loss_type,
                incident_description=intake.incident_description,
                claimant_name=intake.claimant_name,
                claimant_contact=intake.claimant_contact,
                reported_at=intake.reported_at,
                state=intake.state,
                risk_score_at_issuance=features.risk_score_at_issuance,
                policy_inception_days=features.policy_inception_days,
                telematics_available=features.telematics_available,
                telematics_enrolled_but_missing=features.telematics_enrolled_but_missing,
                reporting_delay_days=reporting_delay_days,
                coverage_validated=coverage.covered if coverage else False,
                coverage_limits=policy_record.coverage_limits,
            )
            try:
                fraud_resp = self._fraud_scoring.score_sync(partial)
                collected["fraud_response"] = fraud_resp
                return fraud_resp.model_dump(mode="json")
            except CircuitOpenError as exc:
                return {"error": str(exc), "fallback_score": _DEFAULT_FRAUD_SCORE}

        return {"error": f"unknown tool: {name}"}
