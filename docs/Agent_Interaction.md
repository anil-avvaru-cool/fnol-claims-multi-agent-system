# Agent Interaction Diagram

```
Claimant
    ↓
FNOLAgent
    ├── policy_admin integration → coverage validation
    ├── feature_store integration → enrich_intake()
    │       reads: risk_score_at_issuance, policy_inception_days,
    │              telematics_available, telematics_enrolled_but_missing
    │       (written by insurance-data-platform at quote time — DEC-010)
    ├── rag_client → enterprise-rag-platform (policy doc lookup)
    └── fraud_scoring integration → sync score (<100ms)
                                  → async enrichment (fire-and-forget)
    ↓
DecisionOrchestrator
    ├── _score_to_tier() → LOW / MEDIUM / HIGH / EXTREME
    ├── apply_business_rules() — escalation only, never de-escalation
    └── apply_state_constraints() — DOI compliance
    ↓
┌──────────────────────────────────────────────────────────┐
│ LOW         │ MEDIUM          │ HIGH         │ EXTREME   │
│ STP (auto)  │ Evidence Req    │ SIU referral │ Pay hold  │
│             │                 │ + delay      │ + manual  │
└──────────────────────────────────────────────────────────┘
                                       ↓
                            InvestigatorCopilot
                                ├── case_builder → ai-fraud-detection-platform
                                │       (graph context, SHAP explanation)
                                ├── evidence_checklist (dynamic, SHAP-driven)
                                └── label_store → S3
                                        writes fraud_confirmed_at
                                        (read by insurance-data-platform
                                         retraining pipeline — DEC-007/DEC-013)

DocumentVerificationGraph                              thread_id: doc_verify_{claim_id}
    (LangGraph StateGraph — async, triggered at audit_node completion)
    ├── doc_intake_node → claim store lookup (claim_context, doc_refs)
    ├── [parallel fan-out]
    │       ├── photo_auth_node (EXIF metadata + perceptual hash)
    │       ├── estimate_check_node (regional historical actuals for vehicle/model)
    │       └── narrative_check_node (loss_type ↔ description rule-based consistency)
    ├── doc_decision_node → PASS / FLAG
    └── FLAG → flag_escalation_node
                  ├── active SIU case: append to InvestigatorCopilot evidence_checklist
                  └── STP claim: create manual review task

SubrogationGraph                                       thread_id: subrogation_{claim_id}
    (LangGraph StateGraph — post-settlement, triggered on claim SETTLED event)
    ├── subrogation_intake_node → claim store + settlement_amount (required)
    ├── [parallel fan-out]
    │       ├── liability_scoring_node (police report + telematics_crash_match → at_fault_pct)
    │       └── evidence_assembly_node (police report, photos, witness statements → evidence_score)
    ├── recovery_estimation_node (settlement_amount × at_fault_pct × confidence)
    ├── recovery_routing_node
    │       ├── not viable → subrogation_close_node
    │       └── viable →
    │               ├── recovery > HIGH_VALUE_THRESHOLD → [HITL] senior_handler_review_node
    │               │       ├── APPROVE → subrogation_referral_node
    │               │       └── DECLINE → subrogation_close_node
    │               └── recovery ≤ HIGH_VALUE_THRESHOLD → subrogation_referral_node
    └── subrogation_referral_node → queue recovery demand to recovery team, write referral_id
```

## Cross-Repo Dependencies

| This repo consumes | From | Via |
|---|---|---|
| `risk_score_at_issuance`, `policy_inception_days`, telematics features | insurance-data-platform | feature_store integration (Redis) |
| Fraud score, SHAP values, graph context | ai-fraud-detection-platform | fraud_scoring integration (HTTP) |
| Policy document RAG | enterprise-rag-platform | rag_client (HTTP) |
| Active policy, coverage dates | Policy admin system (source system) | policy_admin integration (HTTP) |

| This repo writes | To | Consumer |
|---|---|---|
| `fraud_confirmed_at` | S3 label store | insurance-data-platform retraining pipeline |
| `doc_verdict`, `doc_evidence_summary` | Claim store | InvestigatorCopilot (evidence checklist), audit |
| `recovery_opportunity`, `referral_id` | Claim store | Recovery team, audit |