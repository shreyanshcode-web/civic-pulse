"""Build provider implementations from environment-backed settings."""

from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from app.core.config import Settings
from app.providers.contracts import (
    EmbeddingProvider,
    GeocodingProvider,
    LLMProvider,
    ObjectStorageProvider,
    SpeechToTextProvider,
    TranslationProvider,
)
from app.providers.local import (
    LocalFilesystemObjectStorageProvider,
    LocalSentenceTransformerEmbeddingProvider,
    LocalSpeechToTextProvider,
    LocalTransformersTranslationProvider,
    MinioObjectStorageProvider,
    NominatimGeocodingProvider,
    OllamaLLMProvider,
    RuleBasedLanguageProvider,
)
from app.providers.google import GoogleAIProvider, GoogleGeminiProvider, GoogleGeminiTranslationProvider, GoogleSpeechToTextProvider


@dataclass(frozen=True)
class ProviderSet:
    llm: LLMProvider
    language: RuleBasedLanguageProvider
    embedding: EmbeddingProvider
    speech_to_text: SpeechToTextProvider
    translation: TranslationProvider
    geocoding: GeocodingProvider
    object_storage: ObjectStorageProvider


def build_provider_set(settings: Settings) -> ProviderSet:
    cache_dir = Path(settings.local_model_cache_dir)
    provider_name = settings.ai_provider.casefold()
    if provider_name == "google":
        google: GoogleAIProvider = GoogleGeminiProvider(
            settings.google_api_key.get_secret_value() if settings.google_api_key else None,
            settings.google_genai_model,
            settings.google_embedding_model,
            settings.embedding_dimensions,
            settings.google_ai_timeout_seconds,
            settings.google_genai_use_vertex,
            settings.google_cloud_project,
            settings.google_cloud_location,
        )
        llm: LLMProvider = google
    elif provider_name == "ollama":
        google = None
        llm = OllamaLLMProvider(settings.ollama_base_url, settings.ollama_model, settings.ollama_timeout_seconds)
    else:
        raise ValueError("AI_PROVIDER must be 'google' or 'ollama'")

    embedding_name = settings.embedding_provider.casefold()
    if embedding_name in {"google", "gemini"} and google is not None:
        embedding: EmbeddingProvider = google
    elif embedding_name == "sentence_transformers":
        embedding = LocalSentenceTransformerEmbeddingProvider(settings.embedding_model, str(cache_dir), settings.local_model_auto_download)
    else:
        raise ValueError("EMBEDDING_PROVIDER must be google with AI_PROVIDER=google or sentence_transformers")

    translation_name = settings.translation_provider.casefold()
    if translation_name in {"google", "gemini"} and google is not None:
        translation: TranslationProvider = GoogleGeminiTranslationProvider(google)
    elif translation_name == "transformers":
        translation = LocalTransformersTranslationProvider(settings.translation_model, str(cache_dir), settings.local_model_auto_download)
    else:
        raise ValueError("TRANSLATION_PROVIDER must be google with AI_PROVIDER=google or transformers")

    speech_name = settings.speech_to_text_provider.casefold()
    if speech_name == "google":
        speech: SpeechToTextProvider = GoogleSpeechToTextProvider(settings.google_speech_language_codes, settings.google_ai_timeout_seconds)
    elif speech_name == "faster_whisper":
        speech = LocalSpeechToTextProvider(
            settings.whisper_model,
            str(cache_dir),
            settings.whisper_device,
            settings.whisper_compute_type,
            settings.local_model_auto_download,
        )
    else:
        raise ValueError("SPEECH_TO_TEXT_PROVIDER must be google or faster_whisper")
    if settings.s3_endpoint and settings.s3_access_key and settings.s3_secret_key:
        storage: ObjectStorageProvider = MinioObjectStorageProvider(
            settings.s3_endpoint,
            settings.s3_access_key,
            settings.s3_secret_key.get_secret_value(),
            settings.object_storage_bucket,
            settings.s3_secure,
        )
    else:
        storage = LocalFilesystemObjectStorageProvider(Path(".civicpulse-uploads"))
    return ProviderSet(
        llm=llm,
        language=RuleBasedLanguageProvider(),
        embedding=embedding,
        speech_to_text=speech,
        translation=translation,
        geocoding=NominatimGeocodingProvider(
            settings.nominatim_base_url,
            settings.nominatim_user_agent,
            settings.nominatim_timeout_seconds,
            settings.nominatim_min_interval_seconds,
        ),
        object_storage=storage,
    )
