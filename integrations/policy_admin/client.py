from __future__ import annotations

from datetime import date
from typing import Optional

import httpx
from pydantic import BaseModel

from config.settings import settings


class PolicyRecord(BaseModel):
    policy_id: str
    policy_number: str
    holder_name: str
    effective_date: date
    expiry_date: date
    coverage_limits: dict[str, float]
    active: bool


class CoverageValidation(BaseModel):
    policy_id: str
    loss_date: date
    covered: bool
    reason: str = ""


class PolicyNotFound(Exception):
    def __init__(self, identifier: str) -> None:
        super().__init__(f"Policy not found: {identifier!r}")
        self.identifier = identifier


class CoverageExpired(Exception):
    def __init__(self, policy_id: str, expiry_date: date, loss_date: date) -> None:
        super().__init__(
            f"Coverage expired for policy {policy_id!r}: "
            f"expiry={expiry_date}, loss_date={loss_date}"
        )
        self.policy_id = policy_id
        self.expiry_date = expiry_date
        self.loss_date = loss_date


class _CoverageResponse(BaseModel):
    policy_id: str
    loss_date: date
    covered: bool
    reason: str = ""
    expiry_date: Optional[date] = None


class PolicyAdminClient:
    def __init__(self, base_url: str | None = None):
        self._base_url = (base_url or settings.POLICY_ADMIN_URL).rstrip("/")

    def get_policy(self, policy_number: str) -> PolicyRecord:
        with httpx.Client() as client:
            response = client.get(f"{self._base_url}/policies/{policy_number}")

        if response.status_code == 404:
            raise PolicyNotFound(policy_number)

        response.raise_for_status()
        return PolicyRecord(**response.json())

    def validate_coverage(self, policy_id: str, loss_date: date) -> CoverageValidation:
        with httpx.Client() as client:
            response = client.get(
                f"{self._base_url}/policies/{policy_id}/coverage",
                params={"loss_date": loss_date.isoformat()},
            )

        if response.status_code == 404:
            raise PolicyNotFound(policy_id)

        response.raise_for_status()
        result = _CoverageResponse(**response.json())

        if not result.covered and result.expiry_date is not None and result.expiry_date < loss_date:
            raise CoverageExpired(policy_id, result.expiry_date, loss_date)

        return CoverageValidation(
            policy_id=result.policy_id,
            loss_date=result.loss_date,
            covered=result.covered,
            reason=result.reason,
        )
