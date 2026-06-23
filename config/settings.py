from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # External service URLs
    FEATURE_STORE_URL: str = "redis://localhost:6379"
    FRAUD_SCORING_URL: str = "http://localhost:8001"
    POLICY_ADMIN_URL: str = "http://localhost:8002"
    RAG_URL: str = "http://localhost:8003"

    # Storage
    S3_LABEL_BUCKET: str = "fnol-labels"

    # Anthropic
    ANTHROPIC_API_KEY: str = ""

    # Runtime environment
    ENV: str = "dev"

    # Fraud tier thresholds (config-driven per T3-1)
    FRAUD_TIER_LOW_MAX: float = 0.25
    FRAUD_TIER_MEDIUM_MAX: float = 0.55
    FRAUD_TIER_HIGH_MAX: float = 0.80

    # Business rule thresholds (T3-2)
    RECENT_POLICY_DAYS: int = 30
    LONG_REPORTING_DELAY_DAYS: int = 90

    # Subrogation minimum recovery to open a file (T7-2)
    SUBROGATION_MIN_RECOVERY: float = 500.0

    # SLA budgets in milliseconds
    FEATURE_STORE_TIMEOUT_MS: int = 10
    FRAUD_SCORE_SYNC_TIMEOUT_MS: int = 100


settings = Settings()
