from __future__ import annotations

import json
import time

import redis
from pydantic import BaseModel

from config.settings import settings


class PolicyFeatures(BaseModel):
    policy_id: str
    risk_score_at_issuance: float
    policy_inception_days: int
    telematics_available: bool
    telematics_enrolled_but_missing: bool


class FeatureStoreTimeout(Exception):
    pass


class FeatureStoreClient:
    _KEY_PREFIX = "policy_features"

    def __init__(self, redis_url: str | None = None, timeout_ms: int | None = None):
        url = redis_url or settings.FEATURE_STORE_URL
        self._redis = redis.from_url(url, decode_responses=True)
        self._timeout_ms = timeout_ms if timeout_ms is not None else settings.FEATURE_STORE_TIMEOUT_MS

    def get_policy_features(self, policy_id: str) -> PolicyFeatures:
        start = time.monotonic()
        raw = self._redis.get(f"{self._KEY_PREFIX}:{policy_id}")
        elapsed_ms = (time.monotonic() - start) * 1000

        if elapsed_ms > self._timeout_ms:
            raise FeatureStoreTimeout(
                f"Feature store read took {elapsed_ms:.1f}ms (SLA: {self._timeout_ms}ms)"
            )

        if raw is None:
            raise KeyError(f"No features found for policy_id={policy_id!r}")

        data = json.loads(raw)
        return PolicyFeatures(policy_id=policy_id, **data)
