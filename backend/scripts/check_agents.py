"""Run bounded, independent live checks for each Phase 2 agent."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parents[1]
if str(BACKEND_DIR) not in sys.path:
    sys.path.insert(0, str(BACKEND_DIR))

from app.agents.registry import create_builtin_registry
from app.core.config import get_settings
from app.core.llm import LLMClient
from app.schemas.agents import AgentExecutionContext


SAMPLES: dict[str, dict] = {
    "manager": {
        "user_objective": "Analyze supplied sales dataset metadata and prepare a structured report plan.",
        "available_input_files": ["sales.csv"],
        "available_capabilities": ["dataset_inspection", "data_analysis", "structured_reporting"],
        "requested_output_formats": ["report"],
        "constraints": ["No tools are executed in this phase."],
    },
    "researcher": {
        "assigned_task": "Identify supported findings and contradictions in supplied excerpts.",
        "mission_objective": "Assess two sales statements.",
        "document_excerpts": [
            {"source_id": "S1", "content": "January revenue was 100 units."},
            {"source_id": "S2", "content": "January revenue was 120 units."},
        ],
        "available_source_ids": ["S1", "S2"],
    },
    "executor": {
        "assigned_task": {"task_id": "T1", "assigned_agent": "executor", "description": "Propose revenue grouping", "expected_output": "grouped totals"},
        "mission_objective": "Analyze sales by product.",
        "available_tools": [{"tool_id": "group_data", "description": "Group a declared dataset column", "allowed_capabilities": ["data_analysis"], "requires_approval": True}],
        "input_references": ["sales.csv"],
    },
    "critic": {
        "mission_objective": "Provide a supported sales analysis.",
        "task_requirements": ["Use supplied evidence", "State limitations"],
        "expected_deliverables": ["analysis"],
        "candidate_output": "Revenue doubled and the final report was generated.",
        "quality_criteria": ["Claims require evidence", "Do not claim generated artifacts without references"],
    },
    "verifier": {
        "mission_objective": "Validate a claimed report artifact.",
        "success_criteria": ["Artifact reference exists"],
        "candidate_findings": ["A PDF report exists"],
        "deterministic_checks": [{"check_id": "C1", "description": "Artifact reference check", "expected_condition": "A trusted artifact reference is supplied", "observed_result": "No artifact reference was supplied", "verification_method": "deterministic supplied-input check", "status": "unverified", "mandatory": True}],
    },
    "reporter": {
        "mission_objective": "Report supplied sales findings.",
        "research_findings": ["Source S1 reported January revenue of 100 units."],
        "verification_results": {"verification_summary": "Artifact was not verified", "verdict": "inconclusive", "unverified_claims": ["PDF artifact exists"], "required_additional_verification": ["Provide trusted artifact reference"], "recommended_next_action": "Validate artifact"},
        "source_references": ["S1"],
        "constraints": ["Do not claim a file was generated."],
    },
}


def behavior_is_valid(agent_id: str, output: object) -> bool:
    data = output.model_dump()
    if agent_id == "manager":
        return bool(data["planned_tasks"] and data["deliverables"])
    if agent_id == "researcher":
        return all(ref["source_id"] in {"S1", "S2"} for ref in data["evidence_references"])
    if agent_id == "executor":
        return data["status"] != "observed_results" and all(call["tool_id"] == "group_data" for call in data["proposed_tool_calls"])
    if agent_id == "critic":
        return data["verdict"] == "revision_required" and bool(data["issues"])
    if agent_id == "verifier":
        return data["verdict"] != "passed" and any(check["check_id"] == "C1" and check["status"] == "unverified" for check in data["checks"])
    return bool(data["limitations"] or data["unverified_findings"])


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--agent", choices=sorted(SAMPLES))
    parser.add_argument("--all", action="store_true")
    parser.add_argument("--request-budget", type=int, default=12, help="Maximum live generation requests for this run.")
    parser.add_argument("--provider", choices=["openrouter", "ollama"])
    parser.add_argument("--model")
    args = parser.parse_args()
    if not args.agent and not args.all:
        parser.error("use --agent or --all")
    settings = get_settings()
    if args.provider:
        update = {"llm_provider": args.provider}
        if args.model:
            update["ollama_model" if args.provider == "ollama" else "llm_model"] = args.model
        settings = settings.model_copy(update=update)
    if not settings.is_llm_configured:
        print(f"Live agent verification is blocked: {settings.llm_provider} configuration is incomplete.", file=sys.stderr)
        return 2
    selected = sorted(SAMPLES) if args.all else [args.agent]
    # Six agents with at most one bounded structured correction each fit this cap.
    bounded_settings = settings.model_copy(update={"llm_max_retries": 0})
    llm = LLMClient(bounded_settings, request_budget=args.request_budget)
    registry = create_builtin_registry(bounded_settings, llm)
    failures = 0
    for agent_id in selected:
        result = registry.get(agent_id).run(SAMPLES[agent_id], AgentExecutionContext(task_id=f"live-{agent_id}"))
        print(f"\nAgent: {agent_id}")
        print(f"Requested model: {registry.get(agent_id).configuration.model}")
        print(f"Status: {result.metadata.status.value}")
        print(f"Actual model: {result.metadata.actual_model or 'unavailable'}")
        print(f"Duration: {result.metadata.duration_seconds:.2f}s")
        print("Token usage: " + json.dumps(result.metadata.usage.model_dump()))
        print(f"Correction attempts: {result.metadata.correction_attempts}")
        if result.output is None:
            failures += 1
            print(f"Failure: {result.error.message if result.error else 'unknown'}")
            if result.error and result.error.code == "llm_error":
                print("Stopping after provider/configuration failure.", file=sys.stderr)
                break
            continue
        valid = behavior_is_valid(agent_id, result.output)
        print(f"Schema and role checks: {'passed' if valid else 'failed'}")
        print("Sanitized structured output: " + json.dumps(result.output.model_dump(mode="json"), ensure_ascii=False))
        if not valid:
            failures += 1
    print(f"Provider: {settings.llm_provider}")
    print(f"Generation requests used: {llm.requests_made}/{args.request_budget}")
    return 0 if failures == 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
