"""Perform an explicit, billable OpenRouter connectivity check."""

from __future__ import annotations

import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.core.llm import LLMClient, LLMError

SYSTEM_MESSAGE = "You are the AI foundation of ORCHESTRA, a multi-agent digital workforce."
USER_MESSAGE = "Briefly explain your role."


def main() -> int:
    settings = get_settings()
    if not settings.openrouter_api_key:
        print("Live connectivity verification is blocked: OPENROUTER_API_KEY is not set.", file=sys.stderr)
        print("Add a valid key to backend/.env, then run: .venv\\Scripts\\python scripts\\check_llm.py", file=sys.stderr)
        return 2
    if not settings.llm_model.strip():
        print("Live connectivity verification is blocked: LLM_MODEL is not set.", file=sys.stderr)
        return 2

    try:
        response = LLMClient(settings).complete(
            system_message=SYSTEM_MESSAGE,
            user_message=USER_MESSAGE,
        )
    except LLMError as exc:
        print(f"Live connectivity verification failed: {exc}", file=sys.stderr)
        return 1

    print("Live connectivity verification succeeded.")
    print(f"Model: {response.model}")
    print(f"Duration: {response.duration_seconds:.2f}s")
    print(
        "Token usage: "
        f"prompt={response.prompt_tokens if response.prompt_tokens is not None else 'unavailable'}, "
        f"completion={response.completion_tokens if response.completion_tokens is not None else 'unavailable'}, "
        f"total={response.total_tokens if response.total_tokens is not None else 'unavailable'}"
    )
    print(f"Response: {response.content}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
