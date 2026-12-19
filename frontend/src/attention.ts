import type { Result } from "./services/api";

export function attention(result: Result) {
  const pending =
    result.status !== "completed" && result.status !== "cancelled";
  const tasks = pending
    ? result.tasks.filter((t) =>
        ["failed", "blocked", "awaiting_tool"].includes(t.status),
      )
    : [];
  const checks = pending
    ? (result.evidence?.checks ?? []).filter(
        (c) =>
          c.mandatory &&
          c.status !== "passed" &&
          c.status !== "not_applicable" &&
          !tasks.some((t) => c.check_id === "task_" + t.definition.task_id),
      )
    : [];
  const issues = pending ? [...new Set(result.report?.unresolved ?? [])] : [];
  return {
    tasks,
    checks,
    issues,
    visible: !!(
      tasks.length ||
      checks.length ||
      issues.length ||
      result.failure
    ),
  };
}
