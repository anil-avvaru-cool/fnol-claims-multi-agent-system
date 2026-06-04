> **Part of the [Redwood AI Insurance Platform](https://github.com/anil-avvaru-cool/redwood-ai-insurance)**
> — an end-to-end intelligent insurance operations platform spanning underwriting through claims settlement.

# FNOL Claims Multi-Agent System

Four specialized agents handling the full claims lifecycle — from first notice of
loss through settlement, with human investigators in the loop where judgment matters.

## Overview

The claims lifecycle involves too many distinct tasks for a single agent to handle
well: intake and triage require different capabilities than document verification,
which require different capabilities than subrogation recovery, which require different
capabilities than investigator support. Four agents, each purpose-built.

## The Four Agents

### 1 — FNOL Agent (intake + triage)
Handles first notice of loss: structured intake from web/mobile/phone, policy
verification, initial fraud risk assessment, and routing to the appropriate workflow.

Consumes `risk_score_at_issuance` from the feature store — the underwriting context
flows into triage without any additional work.

**RAG dependency:** Policy document RAG via `enterprise-rag-platform`.

### 2 — Document Verification Agent
Validates submitted documents against policy records and claim data: photo metadata
analysis, repair estimate cross-referencing, medical billing validation.

**ML dependency:** Vision model (ViT) from `ai-fraud-detection-platform`.

### 3 — Subrogation Agent
Identifies and pursues subrogation recovery opportunities: at-fault party
determination, third-party insurer identification, recovery potential scoring.

### 4 — Investigator Copilot
Augments SIU investigators — not replaces them. Surfaces the right information
at the right time so investigators can close cases faster with higher hit rates.

Capabilities:
- Auto-generated case summary with top SHAP contributors in plain language
- Interactive fraud ring explorer (graph visualization, highlighted risk paths)
- Dynamic evidence checklist based on fraud type and score drivers
- Suggested next actions based on similar historical confirmed fraud cases
- Document verification status integrated from Document Verification Agent

## Workflow Architecture

```
FNOL submission
      │
      ▼
┌─────────────────────────────────────────┐
│           FNOL Agent                    │
│  Intake · Policy check · Initial score  │
└────────────┬────────────────────────────┘
             │
      ┌──────┴──────┐
      ▼             ▼
  score < 0.25  score ≥ 0.25
      │             │
      ▼             ▼
 STP (auto)    Evidence request
               + Doc Verification
                     │
               score ≥ 0.60
                     │
                     ▼
              SIU Referral
              + Subrogation check
                     │
                     ▼
           Investigator Copilot
                     │
              ┌──────┴──────┐
              ▼             ▼
         Confirms        Clears
          fraud          claim
              │
              ▼
         Label store
         → retraining
```

## Status

| Component | Status |
|---|---|
| FNOL Agent | 📋 Planned — Week 5 |
| Document Verification Agent | 📋 Planned — Week 5 |
| Subrogation Agent | 📋 Planned — Week 5 |
| Investigator Copilot | 📋 Planned — Week 5 |
| HITL feedback → label store | 📋 Planned — Week 5 |

## Roadmap

- **Week 5:** FNOL Agent + RAG integration + initial fraud triage
- **Week 5:** Document Verification Agent + vision model integration
- **Week 5:** Investigator Copilot + SHAP summary generation
- **Week 6:** Subrogation Agent + HITL feedback loop to label store
- **Week 7:** Full end-to-end demo on AWS

## Design Decisions

From the [platform Decision Log](https://github.com/anil-avvaru-cool/redwood-ai-insurance/blob/main/docs/DECISION_LOG.md):

| Decision | Summary |
|---|---|
| DEC-010 | `risk_score_at_issuance` available at FNOL time via shared data spine |
| DEC-003 | `telematics_enrolled_but_missing` surfaced to investigators via SHAP |