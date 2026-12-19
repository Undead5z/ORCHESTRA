import test from "node:test";
import assert from "node:assert/strict";
import { attention } from "../src/attention.ts";

const mission = {
  status: "partially_completed",
  tasks: [{ status: "completed", definition: { task_id: "worker" } }],
  evidence: { checks: [{ mandatory: true, status: "passed" }] },
  report: { review_warnings: ["A reviewer disagreed."], unresolved: [] },
};

test("completed tasks and advisory assessments never need attention", () => {
  assert.equal(attention(mission).visible, false);
  const state = attention({
    ...mission,
    report: { unresolved: ["Missing source", "Missing source"] },
  });
  assert.equal(state.visible, true);
  assert.deepEqual(state.tasks, []);
  assert.deepEqual(state.issues, ["Missing source"]);
});
test("a failed mandatory check stays visible without duplicating a blocked task", () => {
  const result = attention({
    ...mission,
    tasks: [
      ...mission.tasks,
      { status: "blocked", definition: { task_id: "second" } },
    ],
    evidence: {
      checks: [
        { mandatory: true, check_id: "task_second", status: "unverified" },
        { mandatory: true, check_id: "sources", status: "failed" },
        { mandatory: false, check_id: "style", status: "failed" },
      ],
    },
  });
  assert.deepEqual(
    result.tasks.map((t) => t.status),
    ["blocked"],
  );
  assert.deepEqual(
    result.checks.map((c) => c.check_id),
    ["sources"],
  );
});
