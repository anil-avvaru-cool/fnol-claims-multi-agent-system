from __future__ import annotations

from integrations.feature_store.client import FeatureStoreTimeout, PolicyFeatures


class FakeFeatureStoreClient:
    def __init__(
        self,
        features: dict[str, PolicyFeatures] | None = None,
        *,
        raise_timeout: bool = False,
    ) -> None:
        self._features: dict[str, PolicyFeatures] = features or {}
        self._raise_timeout = raise_timeout

    def get_policy_features(self, policy_id: str) -> PolicyFeatures:
        if self._raise_timeout:
            raise FeatureStoreTimeout("Simulated timeout")
        if policy_id not in self._features:
            raise KeyError(f"No features found for policy_id={policy_id!r}")
        return self._features[policy_id]
