# Model Compatibility

## Local Ollama result — 2026-12-16

The selected local model is `qwen2.5:7b` served by Ollama at the loopback endpoint. It passed the bounded command below with native non-streaming `/api/chat` requests:

```powershell
.venv/Scripts/python.exe scripts/check_model_compatibility.py --provider ollama --model qwen2.5:7b --request-budget 4
```

| Check | Result |
| --- | --- |
| Basic text | Passed |
| Simple typed JSON | Passed |
| Nested typed JSON | Passed |
| Native JSON Schema (`format` object) | Passed |

The command used four generation requests, had no retries, reported `finish=stop`, and did not contact OpenRouter. Agent acceptance subsequently passed for all six agent families; see `PHASE_02_VERIFICATION.md`.

## OpenRouter compatibility policy

OpenRouter remains an optional, explicitly selected provider. Its current approved zero-cost candidates are catalog-gated before the compatibility script makes a request. Run:

```powershell
.venv/Scripts/python.exe scripts/check_model_compatibility.py --provider openrouter --model <approved-id>
```

The script confirms the model is catalog-listed with zero prompt and completion pricing before its bounded text/JSON checks. Do not infer JSON Schema support from generic catalog metadata; retain local Pydantic and semantic validation for every provider. No paid fallback is selected automatically.
