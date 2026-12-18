import { Sculpture } from "./Studio";
import { roles } from "./roles";
import { useLocation } from "react-router-dom";
import { useCallback, useEffect, useRef, useState } from "react";
import { Link, useNavigate, useSearchParams } from "react-router-dom";
import {
  CloudUpload,
  FileText,
  X,
  ArrowRight,
  Play,
  Download,
  Expand,
  Square,
} from "lucide-react";
import {
  api,
  active,
  errorText,
  useLoad,
  type Artifact,
  type Result,
} from "@/services/api";
import { Badge, Notice, Roster } from "./App";
function explanation(text: string) {
  const messages: Record<string, string> = {
    invalid_arguments: "The proposal had invalid tool arguments.",
    outside_analysis: "This operation did not match the requested analysis.",
    duplicate_success:
      "Skipped a repeated operation because its result was already available.",
    invalid_file_reference:
      "The tool could not access the supplied file reference.",
    task_tool_budget_exhausted:
      "The task reached its tool limit before analysis finished. Try a narrower objective with one file.",
    mission_tool_budget_exhausted:
      "The mission reached its tool limit. Split the analysis into smaller missions.",
    tool_iteration_budget_exhausted:
      "The agent ran out of steps before it could confirm the findings.",
    tool_attempt_budget_exhausted:
      "Too many tool attempts. Check the input format and column names.",
    request_budget_exhausted:
      "The model reached its request limit. Try a smaller task.",
    token_budget_exhausted:
      "The model reached its text limit. Try a smaller input.",
    tool_execution_failed:
      "A tool could not finish. Check the file and requested columns.",
    mission_timeout: "The mission took too long. Try a smaller file.",
  };
  return (
    messages[text] ??
    (/^[a-z]+(_[a-z]+)+$/.test(text) ? text.replaceAll("_", " ") : text)
  );
}
const size = (n: number) =>
  n >= 1048576 ? (n / 1048576).toFixed(2) + " MB" : Math.ceil(n / 1024) + " KB";
const examples = {
  product:
    "Calculate total revenue and revenue by product. Identify the highest-revenue product.",
  text: "Summarize the supplied text and cite the source file.",
  report:
    "Create a PDF report of the key findings in the supplied document with source references.",
  csv: "Inspect the supplied sales dataset, calculate total revenue, determine revenue by product and identify the highest-revenue product using actual tool results.",
  pdf: "Read the supplied PDF, identify the key findings and provide an accurate structured summary with source and page references.",
};
export function Create() {
  const [drag, setDrag] = useState(false),
    goal = useLocation().state?.goal;
  const template = useSearchParams()[0].get("template"),
    navigate = useNavigate(),
    caps = useLoad(api.caps),
    c = caps.data;
  const [objective, edit] = useState(
      template === "csv"
        ? examples.csv
        : template === "pdf"
          ? examples.pdf
          : typeof goal === "string"
            ? goal
            : "",
    ),
    [pdf, report] = useState(true),
    [chart, compare] = useState(template === "csv");
  const [files, attach] = useState<File[]>([]),
    [done, uploaded] = useState<File[]>([]),
    [id, save] = useState(""),
    [busy, stage] = useState(""),
    [error, fail] = useState("");
  function add(items: FileList) {
    if (!c || busy) return;
    const next = [...files, ...items];
    if (next.length > c.max_files)
      return fail("Maximum " + c.max_files + " files.");
    for (const f of next) {
      if (
        !/^[A-Za-z0-9_-][A-Za-z0-9_. -]{0,95}\.(csv|txt|md|pdf)$/i.test(f.name)
      )
        return fail(
          "Use a simple CSV, PDF, TXT or MD filename with up to 96 characters before the extension.",
        );
      if (!f.size || f.size > c.max_mb * 1048576)
        return fail(
          f.name + " must contain data and be at most " + c.max_mb + " MB.",
        );
      if (next.some((g) => g !== f && g.name === f.name))
        return fail("File already selected.");
    }
    if (next.reduce((n, f) => n + f.size, 0) > c.total_mb * 1048576)
      return fail("Combined files exceed " + c.total_mb + " MB.");
    attach(next);
    fail("");
  }
  async function submit() {
    if (busy || !objective.trim()) return;
    fail("");
    stage("Creating mission");
    try {
      const mid =
        id ||
        (
          await api.create({
            objective: objective.trim(),
            pdf_report: pdf,
            comparison_chart: chart,
          })
        ).mission_id;
      save(mid);
      for (const f of files)
        if (!done.includes(f)) {
          stage("Uploading " + f.name);
          await api.upload(mid, f);
          uploaded((prev) => [...prev, f]);
        }
      stage("Starting mission");
      await api.action(mid, "start");
      navigate("/mission/" + mid);
    } catch (e) {
      fail(errorText(e));
    } finally {
      stage("");
    }
  }
  return (
    <form
      onSubmit={(e) => {
        e.preventDefault();
        submit();
      }}
    >
      <section className="panel">
        <h3>
          <label htmlFor="goal">Mission objective</label>
        </h3>
        <textarea
          id="goal"
          required
          disabled={!!id || !!busy}
          maxLength={6000}
          rows={4}
          placeholder="What should the agents accomplish?"
          value={objective}
          onChange={(e) => edit(e.target.value)}
        />
        <div className="row">
          <small>Examples</small>
          {(["csv", "product", "pdf", "text", "report"] as const).map((k) => (
            <button
              type="button"
              key={k}
              disabled={!!id || !!busy}
              onClick={() => {
                edit(examples[k]);
                compare(k === "csv" || k === "product");
                if (k === "report") report(true);
              }}
            >
              {
                {
                  csv: "CSV revenue",
                  product: "Compare products",
                  pdf: "PDF research",
                  text: "Summarize text",
                  report: "Evidence report",
                }[k]
              }
            </button>
          ))}
        </div>
      </section>
      <section className="panel">
        <h3>Input files</h3>
        <Notice {...caps} />
        {c && (
          <label
            className={drag ? "drop hot" : "drop"}
            onDragEnter={() => setDrag(true)}
            onDragLeave={() => setDrag(false)}
            onDragOver={(e) => e.preventDefault()}
            onDrop={(e) => {
              e.preventDefault();
              setDrag(false);
              add(e.dataTransfer.files);
            }}
          >
            <CloudUpload />
            Drop files here or browse
            <small>
              CSV, PDF, TXT, MD · {c.max_files} files · {c.max_mb} MB each ·{" "}
              {c.total_mb} MB total
            </small>
            <input
              type="file"
              multiple
              disabled={!!busy}
              accept=".csv,.pdf,.txt,.md"
              onChange={(e) => {
                if (e.target.files) add(e.target.files);
                e.target.value = "";
              }}
            />
          </label>
        )}
        {files.map((f) => (
          <div key={f.name} className="line">
            <FileText />
            <div>
              {f.name}
              <small>
                {f.name.split(".").pop()?.toUpperCase()} · {size(f.size)} ·{" "}
                {done.includes(f)
                  ? "Uploaded"
                  : busy === "Uploading " + f.name
                    ? "Uploading"
                    : "Queued"}
              </small>
            </div>
            {!done.includes(f) && (
              <button
                type="button"
                aria-label={"Remove " + f.name}
                disabled={!!busy}
                onClick={() => {
                  attach(files.filter((x) => x !== f));
                  fail("");
                }}
              >
                <X />
              </button>
            )}
          </div>
        ))}
      </section>
      <fieldset className="panel" disabled={!!id || !!busy}>
        <h3>Deliverables</h3>
        <div className="grid2">
          <label>
            <input
              type="checkbox"
              checked={pdf}
              onChange={(e) => report(e.target.checked)}
            />{" "}
            Generate PDF report
          </label>
          <label>
            <input
              type="checkbox"
              checked={chart}
              onChange={(e) => compare(e.target.checked)}
            />{" "}
            Generate comparison chart
            <small>Requires suitable grouped data.</small>
          </label>
        </div>
      </fieldset>
      {error && (
        <div role="alert" className="warning">
          {error}{" "}
          {id && (
            <>
              Accepted inputs are saved. Retry here or{" "}
              <Link to={"/mission/" + id}>inspect mission</Link>.
            </>
          )}
        </div>
      )}
      <div className="between">
        <small>One active mission at a time</small>
        <button
          className="primary"
          disabled={!!busy || !objective.trim() || !c}
        >
          <Play />
          {busy || (id ? "Retry mission" : "Start mission")}
        </button>
      </div>
    </form>
  );
}
const finished = (r: Result) => !active(r.status);
export function Workspace({ id, results }: { id: string; results: boolean }) {
  const load = useLoad(
      useCallback(() => api.result(id), [id]),
      1500,
      finished,
    ),
    r = load.data;
  const [pending, set] = useState(""),
    [error, fail] = useState("");
  async function cancel() {
    set("Cancellation requested");
    try {
      await api.action(id, "cancel");
      load.retry();
    } catch (e) {
      set("");
      fail(errorText(e));
    }
  }
  if (!r) return <Notice {...load} />;
  const end = finished(r),
    show = end && results,
    events = r.events,
    start = events.find((e) => e.event_type === "mission_started"),
    last = events.at(-1),
    count = r.tasks.length,
    done = r.summary.task_counts.completed || 0;
  const seconds = start
    ? Math.max(
        0,
        Math.round(
          ((end && last ? Date.parse(last.timestamp) : Date.now()) -
            Date.parse(start.timestamp)) /
            1000,
        ),
      )
    : null;
  const agent = events
    .filter((e) =>
      ["agent_started", "agent_completed", "agent_failed"].includes(
        e.event_type,
      ),
    )
    .at(-1);
  const current =
    !end && agent?.event_type === "agent_started"
      ? agent.agent_role
      : undefined;
  return (
    <>
      <Notice {...load} />
      <section className="panel">
        <div className="between">
          <Badge s={r.status} />
          {end ? (
            <Link
              className="btn primary"
              to={"/mission/" + id + (show ? "" : "/results")}
            >
              {show ? "Execution log" : "View results"} <ArrowRight />
            </Link>
          ) : (
            <button disabled={!!pending} onClick={cancel}>
              <Square />
              {pending || "Cancel mission"}
            </button>
          )}
        </div>
        <h3>{r.summary.objective}</h3>
        <code>{id}</code>
        {!end && r.status !== "created" && (
          <progress
            aria-label="Tasks completed"
            max={count || 1}
            value={count ? done : undefined}
          />
        )}
        <div className="grid4">
          {Object.entries({
            Elapsed:
              seconds === null
                ? "—"
                : Math.floor(seconds / 60) + "m " + (seconds % 60) + "s",
            Tasks: done + " / " + count + " done",
            "Tool runs": r.tool_executions,
            Generations: r.metrics.generation_requests,
          }).map(([k, v]) => (
            <div key={k}>
              <small>{k}</small>
              <strong>{v}</strong>
            </div>
          ))}
        </div>
      </section>
      {(error || r.failure) && (
        <div className="warning">
          {error || explanation(r.failure?.message ?? "")}
        </div>
      )}
      {r.status === "partially_completed" && (
        <div className="warning">
          Review pending. Validated evidence or files may be available even
          though some requirements remain unresolved.
        </div>
      )}
      {show ? (
        <Findings r={r} />
      ) : (
        <>
          <div className="studio">
            <div>
              <Timeline events={events} />
              <h3>Task board</h3>
              <details>
                <summary>Workflow and dependencies</summary>
                <div className="route">
                  {events
                    .filter((e) => e.event_type === "agent_started")
                    .map((e) => (
                      <span key={e.sequence}>{e.agent_role}</span>
                    ))}
                </div>
                {r.tasks.map((t) => (
                  <p key={t.definition.task_id}>
                    {t.definition.dependencies.join(" + ") || "Start"} →{" "}
                    {t.definition.task_id} · {t.definition.assigned_agent}{" "}
                    <Badge s={t.status} />
                  </p>
                ))}
              </details>
              {!count && <p>No tasks assigned.</p>}
              {r.tasks.map((task) => (
                <TaskCard task={task} key={task.definition.task_id} />
              ))}{" "}
            </div>
            <section className="focus panel">
              <small className="eyebrow">
                {current ? "Active agent" : end ? "Execution ended" : "Waiting"}
              </small>
              {roles.map(
                ([name, , desc], i) =>
                  name.toLowerCase() === (current || agent?.agent_role) && (
                    <div key={name} className={current ? "lit" : "idle"}>
                      <Sculpture i={i} />
                      <h3>{name}</h3>
                      <p>{desc}</p>
                      <Badge
                        s={current ? "active" : agent?.event_type || r.status}
                      />
                    </div>
                  ),
              )}
              <Roster
                current={current}
                done={
                  new Set(
                    events
                      .filter((e) => e.event_type === "agent_completed")
                      .map((e) => e.agent_role || ""),
                  )
                }
              />
              {Object.entries(r.operations || {}).map(([op, s]) => (
                <div className="line" key={op}>
                  <code>{op}</code>
                  <Badge s={s} />
                </div>
              ))}
            </section>
          </div>
        </>
      )}
    </>
  );
}
function TaskCard({ task: t }: { task: Result["tasks"][number] }) {
  const d = t.definition;
  return (
    <article className="panel">
      <div className="between">
        <code>
          {d.task_id} · {d.assigned_agent}
        </code>
        <Badge s={t.status} />
      </div>
      <h4>{d.description}</h4>
      <small>Depends on {d.dependencies.join(", ") || "no prior tasks"}</small>
      <p>{d.expected_output}</p>
      {d.required_capabilities.join(" · ")}
      {t.failure && (
        <div className="warning">{explanation(t.failure.message)}</div>
      )}
      {t.output?.interpretation && <p>{t.output.interpretation}</p>}
      {!!t.evidence_references.length && (
        <details>
          <summary>
            Evidence references ({t.evidence_references.length})
          </summary>
          <code>{t.evidence_references.join(", ")}</code>
        </details>
      )}
    </article>
  );
}
function Timeline({ events }: { events: Result["events"] }) {
  const [q, filter] = useState("");
  const stream = useRef<HTMLDivElement>(null),
    follow = useRef(true);
  useEffect(() => {
    const el = stream.current;
    if (el && follow.current && !q) el.scrollTop = el.scrollHeight;
  }, [events.length, q]);
  return (
    <section>
      <div className="between">
        <h3>Mission activity</h3>
        <input
          aria-label="Filter events"
          placeholder="Filter events"
          value={q}
          onChange={(e) => filter(e.target.value)}
        />
      </div>
      <div
        ref={stream}
        onScroll={(e) => {
          const el = e.currentTarget;
          follow.current =
            el.scrollHeight - el.scrollTop - el.clientHeight < 48;
        }}
        className="panel log"
        tabIndex={0}
      >
        {events.map((e) => {
          const title = [
            e.event_type.replaceAll("_", " "),
            e.agent_role,
            e.task_id,
            e.metadata.tool_id,
          ]
            .filter(Boolean)
            .join(" · ");
          return (
            (title + " " + e.summary)
              .toLowerCase()
              .includes(q.toLowerCase()) && (
              <article key={e.sequence} className={e.event_type}>
                {e.agent_role ? (
                  <Sculpture
                    i={Math.max(
                      0,
                      roles.findIndex(
                        ([n]) => n.toLowerCase() === e.agent_role,
                      ),
                    )}
                  />
                ) : (
                  <span className="seq">{e.sequence}</span>
                )}
                <small>{new Date(e.timestamp).toLocaleTimeString()}</small>
                <strong>{title}</strong>
                {e.metadata.tool_id && (
                  <details>
                    <summary>Tool details</summary>
                    {e.metadata.tool_id} · {e.task_id || "Mission"}
                  </details>
                )}
                <p>{explanation(e.metadata.code || e.summary)}</p>
              </article>
            )
          );
        })}
      </div>
    </section>
  );
}
function Findings({ r }: { r: Result }) {
  const report = r.report,
    files = useLoad(useCallback(() => api.files(r.mission_id), [r.mission_id]));
  const recovered = Object.entries(r.operations ?? {}).filter(
    ([, state]) => state === "recovered",
  );
  const seen = new Set<string>();
  function distinct(items: string[]) {
    return items
      .flatMap((item) => item.split(/(?<=[.!?])\s+(?=[A-Z])/))
      .map(explanation)
      .filter((text) => {
        const key = text
          .toLowerCase()
          .replace(/^the\s+/, "")
          .replace(/[^a-z0-9]+/g, " ")
          .trim();
        if (seen.has(key)) return false;
        seen.add(key);
        return true;
      });
  }
  const unresolved = distinct([
    ...r.summary.limitations,
    ...(report?.unresolved ?? []),
    ...(report?.unverified_findings ?? []),
  ]);
  const warnings = distinct([
    ...(report?.review_warnings ?? []),
    ...(report?.limitations ?? []),
  ]);
  return (
    <>
      <section className="panel">
        {report?.numbers_checked && (
          <div className="highlight">
            <small>Verified findings</small>
            <h2>{report.executive_summary}</h2>
            <strong>{report.key_findings[1]}</strong>
            {r.numerical_results
              .filter((n) => n.tool === "group_data")
              .map((n) => (
                <Bars key={n.result_id} data={n.data} />
              ))}
          </div>
        )}
        <h3>{report?.report_title || "Mission summary"}</h3>
        {report?.application_checks && (
          <>
            <h4>Application checks passed</h4>
            <p>{report.application_checks.join(" | ")}</p>
          </>
        )}
        <h4>AI review</h4>
        {report?.numbers_checked && r.status === "completed" ? (
          <details>
            <summary>No unresolved review issues · Raw AI assessments</summary>
            Critic {r.review_verdict} · Verifier {r.verification_verdict}
          </details>
        ) : (
          <div className="row">
            Critic <Badge s={r.review_verdict || "Unavailable"} /> Verifier{" "}
            <Badge s={r.verification_verdict || "Unavailable"} />
          </div>
        )}
        {unresolved.length > 0 && (
          <>
            <h4>Unresolved issues</h4>
            {unresolved.map((n) => (
              <div className="warning" key={n}>
                {n}
              </div>
            ))}
          </>
        )}
        {recovered.length > 0 && (
          <>
            <h4>Recovered operations</h4>
            {recovered.map(([id]) => (
              <p key={id}>
                {id.replaceAll("_", " ").replace("/", " / ")} succeeded on
                retry. Earlier attempts remain in the timeline.
              </p>
            ))}
          </>
        )}
        {warnings.length > 0 && (
          <>
            <details>
              <summary>Advisory model observations ({warnings.length})</summary>
              {warnings.map((n) => (
                <p key={n}>{n}</p>
              ))}
            </details>
          </>
        )}
      </section>
      <details className="citations" open={!report?.numbers_checked}>
        <summary>Tool evidence & citations</summary>
        {report?.validated_research
          ?.flatMap((s) => s.findings)
          .map((c, i) => (
            <article key={i} className="panel">
              {c.finding}
              <small>
                Page {c.page} · {c.source_id} · {c.result_id}
              </small>
            </article>
          ))}
        <div className="grid2">
          {r.numerical_results.map((n) => (
            <article className="panel" key={n.result_id}>
              <h3>{n.tool.replaceAll("_", " ")}</h3>
              <code>{n.result_id}</code>
              <Numbers data={n.data} />
            </article>
          ))}
        </div>
      </details>
      {report && (
        <details open={!report.numbers_checked && r.status === "completed"}>
          <summary>
            {report.numbers_checked || r.status === "completed"
              ? "Report summary"
              : "Unverified report text · May conflict with tool evidence"}
          </summary>
          <p>{report.executive_summary}</p>
          {report.key_findings?.map((t, i) => (
            <p key={i}>{t}</p>
          ))}
          {report.sections?.map((s, i) => (
            <details key={i}>
              <summary>{s.heading}</summary>
              <p>{s.content}</p>
            </details>
          ))}
        </details>
      )}
      <h3>
        Deliverables{files.data ? " (" + files.data.length + " available)" : ""}
      </h3>
      <Notice {...files} />
      {files.data?.length === 0 && <p>No authorized files available.</p>}
      <div className="grid2 downloads">
        {files.data?.map((f) => (
          <FileCard
            key={f.artifact_id}
            id={r.mission_id}
            file={f}
            status={r.status}
          />
        ))}
      </div>
    </>
  );
}
function Numbers({ data }: { data: Record<string, unknown> }) {
  const rows: Record<string, unknown>[] = Array.isArray(data.rows)
    ? data.rows
    : [data];
  const cols = Object.keys(rows[0] || {});
  return (
    <div className="scroll">
      {!Array.isArray(data.rows) ? (
        Object.entries(data).map(([k, v]) => (
          <div key={k} className="line">
            {k}
            <strong>
              {typeof v === "number"
                ? v.toLocaleString("en-US", { maximumSignificantDigits: 12 })
                : String(v)}
            </strong>
          </div>
        ))
      ) : (
        <table>
          <caption>{String(data.operation || "")}</caption>
          <thead>
            <tr>
              {cols.map((c) => (
                <th key={c}>{c}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {rows.map((row, i) => (
              <tr key={i}>
                {cols.map((c) => (
                  <td key={c}>
                    {typeof row[c] === "number"
                      ? row[c].toLocaleString("en-US", {
                          maximumSignificantDigits: 12,
                        })
                      : String(row[c])}
                  </td>
                ))}
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </div>
  );
}
function FileCard({
  file: f,
  id,
  status,
}: {
  file: Artifact;
  id: string;
  status: string;
}) {
  const blob = useLoad(
    useCallback(() => api.blob(id, f.artifact_id), [id, f.artifact_id]),
  );
  const dialog = useRef<HTMLDialogElement>(null),
    [url, set] = useState(""),
    [broken, fail] = useState(false);
  useEffect(() => {
    if (!blob.data) return;
    const href = URL.createObjectURL(blob.data);
    set(href);
    return () => URL.revokeObjectURL(href);
  }, [blob.data]);
  const image = f.media_type === "image/png",
    pdf = f.media_type === "application/pdf";
  return (
    <article className="panel">
      <div className="between">
        <div>
          <strong>{f.filename}</strong>
          <small>
            {f.media_type} · {size(f.size_bytes)} · Integrity checked ·{" "}
            {status === "completed"
              ? "Completed mission"
              : status.replaceAll("_", " ")}
          </small>
        </div>
        {url && (
          <div className="row">
            {(image || pdf) && (
              <button onClick={() => dialog.current?.showModal()}>
                <Expand /> Preview
              </button>
            )}
            <a className="btn primary" href={url} download={f.filename}>
              <Download /> Download
            </a>
          </div>
        )}
      </div>
      <Notice {...blob} />
      {broken && <p>Image preview unavailable. Try downloading the file.</p>}
      {url && image && !broken && (
        <img src={url} alt={f.filename} onError={() => fail(true)} />
      )}
      <dialog ref={dialog} aria-label={f.filename}>
        <button onClick={() => dialog.current?.close()}>
          <X /> Close
        </button>
        {url &&
          (image ? (
            <img src={url} alt={f.filename} />
          ) : pdf ? (
            <iframe title={f.filename} src={url} />
          ) : null)}
      </dialog>
      {!!f.source_refs.length && (
        <details>
          <summary>Source references</summary>
          <code>{f.source_refs.join(" · ")}</code>
        </details>
      )}
    </article>
  );
}

function Bars({ data }: { data: Record<string, unknown> }) {
  const rows: Record<string, unknown>[] = Array.isArray(data.rows)
    ? data.rows
    : [];
  const metric = Object.keys(rows[0] || {}).filter(
    (k) => typeof rows[0][k] === "number",
  );
  if (metric.length !== 1) return null;
  const k = metric[0],
    max = Math.max(...rows.map((r) => Math.abs(Number(r[k]))), 1e-12);
  return (
    <div className="bars">
      <small>{k} by group · magnitude</small>
      {rows.map((r, i) => (
        <div key={i}>
          <span>
            {Object.entries(r)
              .filter(([n]) => n !== k)
              .map(([, v]) => String(v))
              .join(", ")}
          </span>
          <i style={{ width: (100 * Math.abs(Number(r[k]))) / max + "%" }} />
          <strong>
            {Number(r[k]).toLocaleString("en-US", {
              maximumSignificantDigits: 15,
            })}
          </strong>
        </div>
      ))}
    </div>
  );
}
