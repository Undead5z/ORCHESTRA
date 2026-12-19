import { useEffect, useState } from "react";
export type HealthResponse = {
  status: string;
  service: string;
  version: string;
};
type LLM = {
  configured: boolean;
  provider: string;
  model: string;
  message: string;
};
export type Mission = {
  mission_id: string;
  title: string;
  objective: string;
  status: string;
  created_at: string;
  task_counts: Record<string, number>;
  limitations: string[];
  artifact_count: number;
};
export type Artifact = {
  artifact_id: string;
  filename: string;
  media_type: string;
  size_bytes: number;
  sha256: string;
  source_refs: string[];
};
type Task = {
  definition: {
    task_id: string;
    description: string;
    assigned_agent: string;
    required_capabilities: string[];
    dependencies: string[];
    expected_output: string;
  };
  status: string;
  output?: { interpretation?: string };
  failure?: { message: string };
  evidence_references: string[];
};
type Activity = {
  sequence: number;
  timestamp: string;
  summary: string;
  event_type: string;
  agent_role?: string;
  task_id?: string;
  metadata: { diagnostic?: string; tool_id?: string; code?: string };
};
type Report = {
  evidence_only?: boolean;
  unresolved?: string[];
  review_warnings?: string[];
  numbers_checked?: boolean;
  application_checks?: string[];
  report_title: string;
  executive_summary: string;
  key_findings: string[];
  limitations: string[];
  unverified_findings: string[];
  sections: { heading: string; content: string }[];
  validated_research?: {
    findings: {
      source_id: string;
      result_id: string;
      page: number;
      finding: string;
    }[];
  }[];
};
export type Result = {
  operations: Record<string, "pending" | "failed" | "recovered" | "satisfied">;
  status: string;
  mission_id: string;
  summary: Mission;
  tasks: Task[];
  events: Activity[];
  failure?: { message: string };
  report?: Report;
  metrics: {
    generation_requests: number;
    agent_calls: number;
    usage: { total_tokens?: number };
    usage_complete: boolean;
  };
  tool_executions: number;
  review_verdict?: string;
  verification_verdict?: string;
  evidence?: {
    reviews?: {
      role: string;
      summary: string;
      observations: { subject: string; outcome: string; observation: string }[];
    }[];
    requested: boolean;
    sources: Record<string, string>;
    findings: {
      source_id: string;
      result_id: string;
      page: number;
      finding: string;
    }[];
    tools: {
      id: string;
      tool: string;
      agent: string;
      duration: number | null;
      status: string;
      task: string;
      arguments: Record<string, unknown>;
      output: Record<string, unknown>;
      error?: string;
    }[];
    checks: {
      check_id: string;
      description: string;
      observed_result: string;
      verification_method: string;
      mandatory: boolean;
      status: string;
    }[];
  };
  numerical_results: {
    tool: string;
    result_id: string;
    data: Record<string, unknown>;
  }[];
};
export type Caps = {
  max_files: number;
  max_mb: number;
  total_mb: number;
  tools: { id: string; category: string; roles: string[] }[];
};
const base =
  (import.meta.env.VITE_API_URL ?? "http://127.0.0.1:8000").replace(/\/$/, "") +
  "/api";
const path = (id: string) => {
  if (!/^mission_[a-f0-9]{32}$/.test(id))
    throw Error("Invalid mission ID. Open a mission from history.");
  return "/missions/" + encodeURIComponent(id);
};
async function send(p: string, options: RequestInit = {}) {
  const r = await fetch(base + p, {
    signal: AbortSignal.timeout(15000),
    ...options,
  });
  if (!r.ok) {
    const d = (await r.json().catch(() => ({}))).detail;
    throw Error(
      typeof d === "string" ? d : "Request failed (" + r.status + ")",
    );
  }
  return r;
}
const json = async <T>(p: string, options?: RequestInit): Promise<T> =>
  (await send(p, options)).json();
export const getHealth = (signal?: AbortSignal) =>
  json<HealthResponse>("/health", signal ? { signal } : undefined);
export const api = {
  health: async () => {
    const [health, llm] = await Promise.allSettled([
      getHealth(),
      json<LLM>("/health/llm"),
    ]);
    return {
      health: health.status === "fulfilled" ? health.value : null,
      llm: llm.status === "fulfilled" ? llm.value : null,
    };
  },
  caps: () => json<Caps>("/capabilities"),
  list: () => json<Mission[]>("/missions"),
  create: (body: object) =>
    json<Mission>("/missions", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(body),
    }),
  upload: (id: string, file: File) =>
    json<{ file_id: string }>(
      path(id) + "/inputs?filename=" + encodeURIComponent(file.name),
      { method: "POST", body: file, signal: AbortSignal.timeout(60000) },
    ),
  action: (id: string, a: "start" | "cancel") =>
    json<Mission>(path(id) + "/" + a, { method: "POST" }),
  status: (id: string) => json<Mission>(path(id)),
  tasks: (id: string) => json<Task[]>(path(id) + "/tasks"),
  events: (id: string) => json<Activity[]>(path(id) + "/events"),
  result: (id: string) => json<Result>(path(id) + "/result"),
  files: (id: string) => json<Artifact[]>(path(id) + "/artifacts"),
  blob: async (id: string, key: string) =>
    (await send(path(id) + "/artifacts/" + encodeURIComponent(key))).blob(),
};
export const active = (s: string) =>
  [
    "created",
    "planning",
    "executing",
    "reviewing",
    "verifying",
    "reporting",
  ].includes(s);
export const errorText = (e: unknown) =>
  e instanceof Error && e.name === "Error"
    ? e.message
    : "Cannot reach the backend. Check the connection and retry.";
export function useLoad<T>(
  fn: () => Promise<T>,
  interval = 0,
  stop?: (x: T) => boolean,
) {
  const [data, set] = useState<T>(),
    [error, fail] = useState(""),
    [settled, finish] = useState({ tick: -1, time: 0 }),
    [tick, bump] = useState(0);
  useEffect(() => {
    let dead = false,
      timer: number;
    async function load() {
      try {
        const d = await fn();
        if (dead) return;
        set(d);
        fail("");
        if (stop?.(d)) return;
      } catch (e) {
        if (dead) return;
        fail(errorText(e));
      } finally {
        if (!dead) finish({ tick, time: Date.now() });
      }
      if (interval) timer = window.setTimeout(load, interval);
    }
    load();
    return () => {
      dead = true;
      clearTimeout(timer);
    };
  }, [fn, interval, stop, tick]);
  return {
    data,
    error,
    pending: settled.tick !== tick,
    checkedAt: settled.time,
    retry: () => bump((x) => x + 1),
  };
}
