from __future__ import annotations

from datetime import date

from integrations.policy_admin.client import CoverageValidation, PolicyAdminClient


class CoverageValidator:
    def __init__(self, policy_admin: PolicyAdminClient) -> None:
        self._policy_admin = policy_admin

    def validate(self, policy_id: str, loss_date: date, loss_type: str) -> CoverageValidation:
        return self._policy_admin.validate_coverage(policy_id, loss_date)
