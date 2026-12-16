"""Bounded compatibility checks for OpenRouter or native local Ollama."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import httpx
from pydantic import BaseModel, Field, model_validator

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.core.config import get_settings
from app.core.llm import LLMClient, LLMError
from app.schemas.agents import AgentRole

APPROVED_OPENROUTER_MODELS = {"google/gemma-4-26b-a4b-it:free", "google/gemma-4-31b-it:free", "openrouter/free"}


class SimpleJson(BaseModel):
    status: str
    agent: str
    score: int = Field(ge=0, le=100)


class NestedTask(BaseModel):
    task_id: str
    assigned_agent: AgentRole
    dependencies: list[str]
    expected_output: str


class NestedPlan(BaseModel):
    objective: str
    tasks: list[NestedTask] = Field(min_length=2, max_length=2)

    @model_validator(mode="after")
    def dependencies_are_valid(self) -> "NestedPlan":
        ids = {task.task_id for task in self.tasks}
        if len(ids) != 2 or any(dep not in ids or dep == task.task_id for task in self.tasks for dep in task.dependencies):
            raise ValueError("invalid task dependencies")
        return self


def openrouter_catalog_ok(model: str) -> bool:
    response = httpx.get("https://openrouter.ai/api/v1/models", timeout=30)
    response.raise_for_status()
    entry = next((item for item in response.json().get("data", []) if item.get("id") == model), None)
    return bool(entry and entry.get("pricing", {}).get("prompt") == "0" and entry.get("pricing", {}).get("completion") == "0")


def report(label: str, response: object | None, error: Exception | None) -> bool:
    if error:
        print(f"{label}: failed | {error}")
        return False
    print(f"{label}: passed | model={response.model} | finish={response.finish_reason} | duration={response.duration_seconds:.2f}s | prompt={response.prompt_tokens} | completion={response.completion_tokens}")
    return True


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--provider", choices=["openrouter", "ollama"], required=True)
    parser.add_argument("--model", required=True)
    parser.add_argument("--request-budget", type=int, default=4)
    args = parser.parse_args()
    settings = get_settings()
    if args.provider == "openrouter":
        if args.model not in APPROVED_OPENROUTER_MODELS:
            print("Refusing non-approved OpenRouter model.", file=sys.stderr)
            return 3
        try:
            if not openrouter_catalog_ok(args.model):
                print("OpenRouter model is not currently listed as zero-cost.", file=sys.stderr)
                return 3
        except httpx.HTTPError:
            print("OpenRouter model catalog lookup failed.", file=sys.stderr)
            return 3
        settings = settings.model_copy(update={"llm_provider": "openrouter", "llm_model": args.model, "llm_max_retries": 0, "llm_structured_output_retries": 0, "llm_structured_output_mode": "prompt_json"})
    else:
        settings = settings.model_copy(update={"llm_provider": "ollama", "ollama_model": args.model, "llm_max_retries": 0, "llm_structured_output_retries": 0})
    llm = LLMClient(settings, request_budget=args.request_budget)
    status, available, message = llm.provider_status()
    print(f"Provider: {args.provider} | model: {args.model} | status: {status} | {message}")
    if not available:
        return 2
    passed = 0
    try:
        response = llm.complete(system_message="Reply briefly.", user_message="Say ready.", model=args.model, max_output_tokens=64)
        passed += report("A basic text", response, None)
    except LLMError as exc:
        report("A basic text", None, exc)
        return 1
    try:
        response = llm.complete_structured(system_message="Return JSON only.", user_message='Return {"status":"ok","agent":"manager","score":100}.', response_model=SimpleJson, model=args.model, max_output_tokens=128, correction_attempts=0)
        passed += report("B simple JSON", response.response, None)
    except LLMError as exc:
        report("B simple JSON", None, exc)
    try:
        response = llm.complete_structured(system_message="Return JSON only.", user_message="Return objective 'demo' and exactly T1 manager with no dependencies and T2 researcher depending on T1, each with expected output.", response_model=NestedPlan, model=args.model, max_output_tokens=256, correction_attempts=0)
        passed += report("C nested JSON", response.response, None)
    except LLMError as exc:
        report("C nested JSON", None, exc)
    try:
        native = llm.complete(system_message="Return JSON only.", user_message='Return {"status":"ok","agent":"manager","score":100}.', model=args.model, max_output_tokens=128, response_format={"type": "ollama_json_schema", "schema": SimpleJson.model_json_schema()} if args.provider == "ollama" else {"type": "json_object"})
        SimpleJson.model_validate_json(native.content)
        passed += report("D native JSON", native, None)
    except (LLMError, ValueError) as exc:
        report("D native JSON", None, exc)
    print(f"Generation requests used: {llm.requests_made}/{args.request_budget}")
    print("Overall compatibility verdict: " + ("passed" if passed == 4 else "failed"))
    return 0 if passed == 4 else 1


if __name__ == "__main__":
    raise SystemExit(main())
