# LLM Configuration

`LLM_PROVIDER` selects exactly one provider: `ollama` or `openrouter`. `LLM_ALLOW_PROVIDER_FALLBACK=false` is explicit policy; no request silently falls back across providers.

## Ollama (default)

The default local configuration is:

```dotenv
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen2.5:7b
OLLAMA_TIMEOUT_SECONDS=300
OLLAMA_CONTEXT_LENGTH=4096
OLLAMA_KEEP_ALIVE=10m
OLLAMA_STRUCTURED_OUTPUT_MODE=json_schema
```

`OLLAMA_BASE_URL` is validated as loopback-only. The backend uses native non-streaming `POST /api/chat`, sends `temperature`, `num_ctx`, `num_predict`, and `keep_alive`, and normalizes native duration and token fields into the existing `LLMResponse` contract. Ollama needs no API key. `/api/health/llm` performs a bounded `/api/tags` check and reports `local_server_unavailable`, `local_model_missing`, or `local_model_available`; it does not generate text.

For structured calls, `json_schema` sends the compact Pydantic schema as Ollama's native `format` object; `json_object` sends `format: "json"`; `prompt_json` relies on prompting. All modes retain strict local Pydantic and semantic validation.

## OpenRouter (optional)

Set `LLM_PROVIDER=openrouter`, `OPENROUTER_API_KEY`, and `LLM_MODEL` to use the retained OpenAI-SDK/OpenRouter integration. Empty role-specific `*_MODEL` variables fall back to the active provider model. OpenRouter behavior remains bounded by `LLM_MAX_RETRIES`; key and model failures are configuration errors.

`LLM_STRUCTURED_OUTPUT_MODE` supports `auto`, `prompt_json`, `json_object`, and `json_schema` for OpenRouter. `LLM_STRUCTURED_OUTPUT_RETRIES` bounds corrective JSON requests separately from transport retries. Empty final content, missing choices, truncation, malformed JSON, and schema-invalid output are rejected rather than fabricated.

## Explicit verification

```powershell
.venv/Scripts/python.exe scripts/check_llm.py --provider ollama
.venv/Scripts/python.exe scripts/check_model_compatibility.py --provider ollama --model qwen2.5:7b
.venv/Scripts/python.exe scripts/check_agents.py --all --provider ollama --model qwen2.5:7b
```

The compatibility command has a strict generation budget (default four). Agent acceptance has a separate bounded budget (default twelve). Neither command exposes credentials or raw provider failures.
