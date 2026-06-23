> **Part of the [Redwood AI Insurance Platform](https://github.com/anil-avvaru-cool/redwood-ai-insurance)**
> — an end-to-end intelligent insurance operations platform spanning underwriting through claims settlement.

# FNOL Claims Multi-Agent System

Four-agent orchestration system covering intake through settlement — FNOL Agent,
Document Verification, Subrogation Agent, and Investigator Copilot.

## Overview

When a claim arrives, it does not flow through a single model. It moves through
a choreographed sequence of specialist agents, each with a narrow responsibility:

- **FNOL Agent** — structured intake, policy lookup, triage, initial risk tier
- **Document Verification Agent** — photo authentication, estimate cross-check, narrative consistency
- **Subrogation Agent** — third-party liability identification, recovery opportunity scoring
- **Investigator Copilot** — HITL interface for SIU escalations; case summary, graph visualisation, evidence checklist

RAG capabilities (policy document lookup, underwriting guidelines) are provided by
[enterprise-rag-platform](https://github.com/anil-avvaru-cool/enterprise-rag-platform).
Feature store reads and entity lookups are provided by
[insurance-data-platform](https://github.com/anil-avvaru-cool/insurance-data-platform).
Fraud scores are consumed from
[ai-fraud-detection-platform](https://github.com/anil-avvaru-cool/ai-fraud-detection-platform).

## Architecture

```
Claimant (web / mobile / phone)
          ↓
    FNOL Agent                      ← policy lookup via policy_admin integration
          ↓                           RAG: policy docs via enterprise-rag-platform
    Document Verification           ← image auth, estimate cross-check
          ↓
    Fraud Score (async)             ← reads from ai-fraud-detection-platform
          ↓
  Decision Orchestration
  ┌───────┴────────────┬───────────────┐
  ▼                    ▼               ▼
STP (auto)    Evidence Request   SIU Escalation
                                       ↓
                              Investigator Copilot   ← HITL
                                       ↓
                              Label Store → Retraining feedback
          ↓
    Subrogation Agent               ← runs post-settlement
```

## Status

In active development — 2026 Q2.

| Component | Status |
|---|---|
| FNOL Agent | 📋 Planned — Week 5 |
| Document Verification Agent | 📋 Planned — Week 5 |
| Subrogation Agent | 📋 Planned — Week 5 |
| Investigator Copilot | 📋 Planned — Week 5 |
| Decision Orchestration | 📋 Planned — Week 5 |
| API (FastAPI) | 📋 Planned — Week 5 |
| AWS Deployment | 📋 Planned — Week 7 |

## Roadmap

- **Week 5:** All four agents + orchestration layer + FastAPI endpoints
- **Week 6:** HITL feedback loop → label store → retraining trigger
- **Week 7:** AWS Lambda deployment + async enrichment path

## Design Decisions

From the [platform Decision Log](https://github.com/anil-avvaru-cool/redwood-ai-insurance/blob/main/docs/DECISION_LOG.md):

| Decision | Relevance to this repo |
|---|---|
| DEC-014 | All LLM calls go through the OpenAI-compatible endpoint in `enterprise-rag-platform/config.py` — no direct cloud-provider SDK calls in this repo |
| DEC-010 | `risk_score_at_issuance` consumed from feature store at FNOL time — not recomputed |
| DEC-003 | `telematics_enrolled_but_missing` read from feature store — fraud signal surfaced to Investigator Copilot via SHAP |
| DEC-007 | `fraud_confirmed_at` written by label store post-SIU — feeds retraining pipeline in insurance-data-platform |

### LLM Substrate Constraint (DEC-014)

All agents in this repo that call an LLM must use the OpenAI-compatible interface
configured in `enterprise-rag-platform/config.py`:

```python
from enterprise_rag_platform import config

# correct — uses the configured substrate-agnostic endpoint
client = openai.OpenAI(base_url=config.LLM_BASE_URL, api_key=config.LLM_API_KEY)

# wrong — direct SDK call, breaks portability for regulated/on-prem deployments
import boto3
bedrock = boto3.client("bedrock-runtime")
```

This applies to all four agents (FNOL, Document Verification, Subrogation, Investigator
Copilot) and the decision orchestrator. The deployment substrate (Bedrock, Azure OpenAI,
vLLM on-prem) is determined by environment config — not by application code. See
[DEPLOYMENT_TOPOLOGIES.md](https://github.com/anil-avvaru-cool/redwood-ai-insurance/blob/main/docs/DEPLOYMENT_TOPOLOGIES.md)
for the full substrate matrix.

## Git Repository Structure

```text
fnol-claims-multi-agent-system/
├── README.md
├── pyproject.toml
├── .gitignore
│
├── agents/
│   ├── fnol_agent/
│   │   ├── __init__.py
│   │   ├── agent.py
│   │   ├── coverage_validator.py
│   │   └── rag_client.py
│   │
│   ├── document_verification/
│   │   ├── __init__.py
│   │   ├── agent.py
│   │   ├── photo_authenticator.py
│   │   ├── estimate_checker.py
│   │   └── narrative_checker.py
│   │
│   ├── subrogation_agent/
│   │   ├── __init__.py
│   │   ├── agent.py
│   │   ├── liability_scorer.py
│   │   └── recovery_estimator.py
│   │
│   └── investigator_copilot/
│       ├── __init__.py
│       ├── agent.py
│       ├── case_builder.py
│       ├── evidence_checklist.py
│       └── label_store.py
│
├── integrations/
│   ├── __init__.py
│   ├── feature_store/
│   │   ├── __init__.py
│   │   └── client.py
│   ├── fraud_scoring/
│   │   ├── __init__.py
│   │   └── client.py
│   └── policy_admin/
│       ├── __init__.py
│       └── client.py
│
├── decision/
│   ├── __init__.py
│   ├── orchestrator.py
│   ├── rules.py
│   └── state_compliance.py
│
├── orchestration/
│   ├── __init__.py
│   └── pipeline.py
│
├── models/
│   ├── __init__.py
│   ├── claim.py
│   ├── investigation.py
│   └── subrogation.py
│
├── api/
│   ├── __init__.py
│   ├── app.py
│   └── routes.py
│
├── config/
│   ├── __init__.py
│   └── settings.py
│
├── monitoring/
│   ├── __init__.py
│   ├── override_tracker.py
│   └── latency_tracker.py
│
├── tests/
│   ├── __init__.py
│   ├── agents/
│   │   ├── __init__.py
│   │   ├── test_fnol_agent.py
│   │   └── test_document_verification.py
│   ├── orchestration/
│   │   ├── __init__.py
│   │   └── test_decision_orchestrator.py
│   └── integration/
│       ├── __init__.py
│       └── test_label_store.py
│
└── docs/
    └── AGENT_INTERACTION.md
```