from __future__ import annotations

from datetime import date

from integrations.policy_admin.client import (
    CoverageExpired,
    CoverageValidation,
    PolicyNotFound,
    PolicyRecord,
)


class FakePolicyAdminClient:
    def __init__(
        self,
        policies: dict[str, PolicyRecord] | None = None,
        *,
        not_found: set[str] | None = None,
        coverage_expired: set[str] | None = None,
    ) -> None:
        self._policies: dict[str, PolicyRecord] = policies or {}
        self._not_found: set[str] = not_found or set()
        self._coverage_expired: set[str] = coverage_expired or set()

    def get_policy(self, policy_number: str) -> PolicyRecord:
        if policy_number in self._not_found or policy_number not in self._policies:
            raise PolicyNotFound(policy_number)
        return self._policies[policy_number]

    def validate_coverage(self, policy_id: str, loss_date: date) -> CoverageValidation:
        if policy_id in self._not_found:
            raise PolicyNotFound(policy_id)
        if policy_id in self._coverage_expired:
            record = self._policies.get(policy_id)
            expiry = record.expiry_date if record else loss_date
            raise CoverageExpired(policy_id, expiry, loss_date)
        return CoverageValidation(policy_id=policy_id, loss_date=loss_date, covered=True)
