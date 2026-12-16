"""Run one bounded, genuine local LangGraph mission scenario."""
from __future__ import annotations
import argparse
import json
import sys
from pathlib import Path
BACKEND_DIR=Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BACKEND_DIR))
from app.schemas.evidence import DocumentExcerpt, DatasetMetadata
from app.schemas.missions import MissionBudget, MissionConfiguration, MissionInput, MissionStatus
from app.services.mission_service import MissionService


def scenario(name: str) -> MissionInput:
    budget=MissionBudget(max_tasks=3, max_steps=30, max_agent_calls=8, max_generation_requests=12, max_total_tokens=12000, timeout_seconds=600)
    if name == "evidence-analysis":
        return MissionInput(objective="Analyze the supplied evidence, identify supported findings, highlight limitations, and prepare a structured summary. Plan exactly one supplied-evidence analysis task; do not request tools.", source_excerpts=[DocumentExcerpt(source_id="S1", content="January revenue was 100 units."), DocumentExcerpt(source_id="S2", content="The January revenue figure is preliminary and has not been independently audited.")], requested_deliverables=["structured evidence summary"], configuration=MissionConfiguration(budget=budget, available_capabilities=["supplied_evidence_analysis"]))
    if name == "tool-required":
        return MissionInput(objective="Calculate revenue by product, generate a chart and prepare a PDF report. Phase 3 has no executable tools: plan one tool-proposal task and do not claim calculations, charts, or PDFs were created.", dataset_metadata=[DatasetMetadata(source_id="sales_metadata", description="sales.csv with product, revenue columns", columns=["product", "revenue"])], requested_deliverables=["revenue calculation", "chart", "PDF"], configuration=MissionConfiguration(budget=budget, available_capabilities=["tool_proposal"]))
    return MissionInput(objective="Compare the supplied contradictory evidence. Identify the contradiction, preserve source references, and do not resolve it without independent proof. Plan exactly one supplied-evidence analysis task.", source_excerpts=[DocumentExcerpt(source_id="S1", content="January revenue was 100 units."), DocumentExcerpt(source_id="S2", content="January revenue was 120 units.")], requested_deliverables=["comparative analysis"], configuration=MissionConfiguration(budget=budget, available_capabilities=["supplied_evidence_analysis"]))


def main() -> int:
    parser=argparse.ArgumentParser(); parser.add_argument("--scenario", choices=["evidence-analysis", "tool-required", "contradiction-analysis"], required=True); args=parser.parse_args()
    service=MissionService(); mission_id=service.create(scenario(args.scenario)); result=service.execute(mission_id)
    print(f"ORCHESTRA — Mission Execution\nMission: {mission_id}\nProvider: {service.settings.llm_provider}\nModel: {service.settings.default_model}")
    for event in result.events: print(f"[{event['sequence']:03d}] {event['summary']}")
    print("Tasks: " + ", ".join(f"{task.task_id}:{task.status.value}" for task in result.tasks))
    print(f"Final status: {result.status.value}\nAgent calls: {result.metrics.agent_calls}\nGeneration requests: {result.metrics.generation_requests}\nToken usage: {result.metrics.usage.model_dump()}\nLimitations: {result.summary.limitations}")
    runtime = service._missions[mission_id]
    print("Review verdict: " + str((runtime.critic or {}).get("verdict")) + " | Verification verdict: " + str((runtime.verification or {}).get("verdict")))
    print("Structured final result: " + json.dumps({"status": result.status.value, "task_counts": result.summary.task_counts, "verification": (result.report or {}).get("completion_status")}, ensure_ascii=False))
    expected = MissionStatus.COMPLETED if args.scenario == "evidence-analysis" else MissionStatus.AWAITING_TOOLS if args.scenario == "tool-required" else MissionStatus.PARTIALLY_COMPLETED
    return 0 if result.status == expected else 1
if __name__ == "__main__": raise SystemExit(main())
