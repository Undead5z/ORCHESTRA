"""Perform an explicit real connectivity check for the selected provider."""

from __future__ import annotations

import argparse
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
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["openrouter", "ollama"])
    args = parser.parse_args()
    settings = get_settings()
    if args.provider:
        settings = settings.model_copy(update={"llm_provider": args.provider})
    if not settings.is_llm_configured:
        print(f"Live connectivity verification is blocked: {settings.llm_provider} configuration is incomplete.", file=sys.stderr)
        return 2
    try:
        response = LLMClient(settings, request_budget=1).complete(
            system_message=SYSTEM_MESSAGE, user_message=USER_MESSAGE,
        )
    except LLMError as exc:
        print(f"Live connectivity verification failed: {exc}", file=sys.stderr)
        return 1
    print("Live connectivity verification succeeded.")
    print(f"Provider: {settings.llm_provider}")
    print(f"Model: {response.model}")
    print(f"Finish reason: {response.finish_reason or 'unavailable'}")
    print(f"Duration: {response.duration_seconds:.2f}s")
    print(f"Token usage: prompt={response.prompt_tokens}, completion={response.completion_tokens}, total={response.total_tokens}")
    print(f"Response: {response.content}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
