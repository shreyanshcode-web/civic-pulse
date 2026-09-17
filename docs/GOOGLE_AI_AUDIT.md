# Google AI audit

## Implemented backend integration

`GoogleAIProvider` in `backend/app/providers/google.py` is the production-facing provider abstraction. `GoogleGeminiProvider` is an explicit alias for it. The provider is selected with `AI_PROVIDER=google`; local Ollama and local model providers remain development fallbacks.

| Capability | Implementation | Status | Evidence |
|---|---|---|---|
| Credential isolation | `GOOGLE_API_KEY` is read only by the backend settings object; mobile source and API responses never receive it. | PASS | Configuration and API diagnostic inspection. |
| Structured request understanding | Gemini `generateContent` uses `responseMimeType=application/json` and the Pydantic-generated `StructuredExtraction` JSON schema; the response is validated by Pydantic. | PASS (mocked) | `backend/tests/test_google_provider.py`. |
| Multilingual normalization | Original text and language are stored; translation is stored separately; Gemini receives the original language with the content. | PASS (code path) | `RequestProcessor` and `RequestTranslation`. |
| Semantic embedding | Gemini `embedContent` result is dimension-checked before pgvector/SQLite persistence. | PASS (mocked) | `backend/tests/test_google_provider.py`. |
| Evidence explanation | `explain_recommendation` receives structured evidence only and instructs Gemini not to invent metrics. | PASS (adapter) | `GoogleAIProvider.explain_recommendation`. |
| Non-expensive diagnostics | `GET /api/v1/health/ai` lists provider/model readiness without generating content. | PASS | Local unconfigured response verified. |
| Google Cloud Speech | `GoogleSpeechToTextProvider` calls Cloud Speech using ADC and accepts WAV, FLAC, OGG, WEBM, MP3, and Android 3GP/AMR. | PARTIAL | No ADC-enabled account and supported voice sample were available for a live call. |
| Live Gemini request | Requires a supplied credential. | NOT RUN | No `GOOGLE_API_KEY` or Vertex ADC was supplied. |

## Configuration

Use the backend environment only:

```env
AI_PROVIDER=google
EMBEDDING_PROVIDER=google
TRANSLATION_PROVIDER=google
SPEECH_TO_TEXT_PROVIDER=google
GOOGLE_API_KEY=replace-with-secret
GOOGLE_GENAI_MODEL=gemini-2.5-flash
GOOGLE_EMBEDDING_MODEL=gemini-embedding-001
GOOGLE_GENAI_USE_VERTEX=false
GOOGLE_SPEECH_LANGUAGE_CODES=hi-IN,en-IN,bn-IN,ta-IN,te-IN,mr-IN
```

For Vertex, set `GOOGLE_GENAI_USE_VERTEX=true`, `GOOGLE_CLOUD_PROJECT`, and `GOOGLE_CLOUD_LOCATION`, then supply Application Default Credentials to the API and worker identities. Cloud Speech always uses ADC.

## Required live verification record

Once credentials are configured, run a Hindi text request and a supported Hindi audio file through the worker. Add a row using this format; do not record prompts, transcripts, keys, tokens, or personal data.

| Request ID | Operation | Provider | Model | Result | Latency ms |
|---|---|---|---|---|---|
| `<UUID>` | structured extraction | Google Gemini | configured model | PASS/FAIL | `<ms>` |
| `<UUID>` | embedding | Google Gemini | configured embedding model | PASS/FAIL | `<ms>` |
| `<UUID>` | Hindi speech-to-text | Google Cloud Speech | v1 | PASS/FAIL | `<ms>` |

The official Gemini documentation describes structured JSON output and embeddings; the implementation deliberately uses those API capabilities rather than treating Google AI as a documentation-only dependency.
