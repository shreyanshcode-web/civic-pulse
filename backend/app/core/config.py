"""Environment-backed application configuration."""

from __future__ import annotations

from functools import lru_cache

from pydantic import AliasChoices, Field, SecretStr, field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Typed settings shared by the API, workers, and migration tooling."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    app_name: str = "CivicPulse AI API"
    app_environment: str = Field(
        default="development",
        validation_alias=AliasChoices("APP_ENVIRONMENT", "APP_ENV"),
    )
    api_v1_prefix: str = "/api/v1"
    log_level: str = "INFO"
    enable_docs: bool = True
    data_mode: str = "synthetic"
    auto_create_schema: bool = True
    auth_required: bool = False
    minimum_review_confidence: float = Field(default=0.60, ge=0.0, le=1.0)
    max_upload_bytes: int = Field(default=25_000_000, gt=0)
    rate_limit_requests_per_minute: int = Field(default=30, ge=1, le=10_000)
    allow_in_process_tasks: bool = True
    enable_rule_based_fallback: bool = True

    # AI provider selection. Google is the competition/production path; local
    # Ollama remains available for offline development and explicit fallback.
    ai_provider: str = "ollama"
    google_api_key: SecretStr | None = None
    google_genai_model: str = "gemini-2.5-flash"
    google_embedding_model: str = "gemini-embedding-001"
    google_genai_use_vertex: bool = False
    google_cloud_project: str | None = None
    google_cloud_location: str = "us-central1"
    google_ai_timeout_seconds: float = Field(default=30.0, gt=0, le=300)
    google_speech_language_codes: list[str] = Field(default_factory=lambda: ["hi-IN", "en-IN", "bn-IN", "ta-IN", "te-IN", "mr-IN"])
    ollama_base_url: str = "http://localhost:11434"
    ollama_model: str = "llama3.2:3b"
    ollama_timeout_seconds: float = Field(default=20.0, gt=0, le=300)
    embedding_provider: str = "sentence_transformers"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dimensions: int = Field(default=384, ge=8, le=4096)
    translation_provider: str = "transformers"
    translation_model: str = "facebook/nllb-200-distilled-600M"
    normalized_language: str = "en"
    speech_to_text_provider: str = "faster_whisper"
    whisper_model: str = "small"
    whisper_device: str = "cpu"
    whisper_compute_type: str = "int8"
    local_model_cache_dir: str = ".civicpulse-models"
    local_model_auto_download: bool = False

    # Public Nominatim is rate-limited and cached. A government/self-hosted
    # endpoint can replace this URL without touching business logic.
    nominatim_base_url: str = "https://nominatim.openstreetmap.org"
    nominatim_user_agent: str = "civicpulse-local-mvp/0.1 (local-development)"
    nominatim_timeout_seconds: float = Field(default=10.0, gt=0, le=60)
    nominatim_min_interval_seconds: float = Field(default=1.0, ge=0, le=10)

    database_url: str = "sqlite:///./civicpulse.db"
    database_echo: bool = False
    redis_url: str | None = None
    object_storage_url: str | None = Field(default=None, validation_alias=AliasChoices("OBJECT_STORAGE_URL", "S3_ENDPOINT"))
    object_storage_bucket: str = Field(default="civicpulse-uploads", validation_alias=AliasChoices("OBJECT_STORAGE_BUCKET", "S3_BUCKET"))
    s3_access_key: str | None = Field(default=None, validation_alias=AliasChoices("S3_ACCESS_KEY", "MINIO_ROOT_USER"))
    s3_secret_key: SecretStr | None = Field(default=None, validation_alias=AliasChoices("S3_SECRET_KEY", "MINIO_ROOT_PASSWORD"))
    s3_secure: bool = False

    cors_origins: list[str] = Field(
        default_factory=lambda: ["http://localhost:3000", "http://127.0.0.1:3000"]
    )
    jwt_secret: SecretStr = SecretStr("change-me-before-deployment")
    jwt_algorithm: str = "HS256"

    @field_validator("cors_origins", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: str | list[str] | None) -> list[str]:
        if value is None or value == "":
            return []
        if isinstance(value, str):
            return [origin.strip() for origin in value.split(",") if origin.strip()]
        return value

    @field_validator("google_speech_language_codes", mode="before")
    @classmethod
    def parse_google_speech_languages(cls, value: str | list[str] | None) -> list[str]:
        if value is None or value == "":
            return ["hi-IN", "en-IN", "bn-IN", "ta-IN", "te-IN", "mr-IN"]
        if isinstance(value, str):
            return [item.strip() for item in value.split(",") if item.strip()]
        return value

    @model_validator(mode="after")
    def validate_production_settings(self) -> "Settings":
        environment = self.app_environment.lower()
        if environment in {"production", "prod"}:
            if self.jwt_secret.get_secret_value() == "change-me-before-deployment":
                raise ValueError("JWT_SECRET must be changed in production")
            if "*" in self.cors_origins:
                raise ValueError("CORS_ORIGINS cannot use '*' in production")
            if not self.auth_required:
                raise ValueError("AUTH_REQUIRED must be enabled in production")
            if self.auto_create_schema:
                raise ValueError("AUTO_CREATE_SCHEMA must be disabled in production")
            if self.ai_provider.casefold() == "google" and not self.google_genai_use_vertex and self.google_api_key is None:
                raise ValueError("GOOGLE_API_KEY is required when AI_PROVIDER=google without Vertex AI")
            if self.ai_provider.casefold() == "google" and self.google_genai_use_vertex and not self.google_cloud_project:
                raise ValueError("GOOGLE_CLOUD_PROJECT is required when GOOGLE_GENAI_USE_VERTEX=true")
        return self

    @property
    def is_production(self) -> bool:
        return self.app_environment.lower() in {"production", "prod"}

    @property
    def s3_endpoint(self) -> str | None:
        return self.object_storage_url


@lru_cache
def get_settings() -> Settings:
    """Return the process-wide settings instance."""

    return Settings()
