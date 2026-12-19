import { Process } from "./Process";
import { SearchField, Choice } from "./Controls";
import { Landing, Theme, Sculpture } from "./Studio";
import { useCallback, useEffect, useState } from "react";
import {
  Link,
  NavLink,
  Route,
  Routes,
  useLocation,
  useParams,
} from "react-router-dom";
import {
  GitFork,
  Network,
  ArrowRight,
  LayoutDashboard,
  Plus,
  History,
  Settings,
  Menu,
  X,
  Activity,
  PanelLeft,
  Server,
  Database,
  FileSearch,
  RefreshCw,
  ChevronRight,
  Layers,
  CheckCircle,
  Clock,
  AlertCircle,
  Info,
  Check,
} from "lucide-react";
import { api, useLoad, active, type Mission } from "@/services/api";
import { Create, Workspace } from "./Mission";

import { roles, profiles } from "./roles";
const nav = [
  ["/dashboard", "Mission Control", LayoutDashboard],
  ["/new", "Create Mission", Plus],
  ["/history", "Mission History", History],
  ["/agents", "Agents & Tools", Network],
  ["/settings", "Settings", Settings],
] as const;
function Mark() {
  return (
    <svg viewBox="0 0 64 64" className="mark" aria-hidden="true">
      {roles.map(([n], i) => (
        <g key={n} transform={"rotate(" + i * 60 + " 32 32)"}>
          <path
            d="M32 8Q47 8 53 20M32 8Q43 29 32 32"
            fill="none"
            stroke="currentColor"
            strokeWidth="3"
          />
          <circle cx="32" cy="8" r="5" fill="currentColor" />
        </g>
      ))}
      <circle cx="32" cy="32" r="7" fill="currentColor" />
    </svg>
  );
}
export function Brand() {
  return (
    <Link to="/" aria-label="ORCHESTRA home" className="brand">
      <Mark />
      <span>ORCHESTRA</span>
    </Link>
  );
}
type Health = ReturnType<
  typeof useLoad<Awaited<ReturnType<typeof api.health>>>
>;
function Lights({ health }: { health: Health }) {
  return (
    <div className="lights">
      {["Backend", "Ollama"].map((n, i) => (
        <span
          key={n}
          title={
            !health.data
              ? "Checking"
              : (
                    i
                      ? health.data.llm?.provider === "ollama" &&
                        health.data.llm.configured
                      : health.data.health?.status === "healthy"
                  )
                ? "Connected"
                : "Unavailable"
          }
        >
          <i
            className={
              !health.data
                ? ""
                : (
                      i
                        ? health.data.llm?.provider === "ollama" &&
                          health.data.llm.configured
                        : health.data.health?.status === "healthy"
                    )
                  ? "ok"
                  : "bad"
            }
          />
          {n}
        </span>
      ))}
    </div>
  );
}
const descriptions: Record<string, string> = {
  list_input_files: "List the files attached to this mission.",
  inspect_file: "Check a registered file’s type and size.",
  read_text: "Read supplied text or Markdown.",
  read_pdf: "Extract text from PDF pages.",
  inspect_csv: "Inspect the column names and row count.",
  check_missing_values: "Count missing cells by column.",
  clean_dataset: "Apply approved cleaning steps to a dataset.",
  calculate_statistics: "Compute summary statistics for a numeric column.",
  group_data: "Aggregate values by one or more columns.",
  filter_data: "Select rows using a supported condition.",
  calculate: "Evaluate an approved arithmetic operation.",
  generate_chart: "Plot values from a dataset.",
  generate_comparison_chart: "Compare groups in a chart.",
  generate_pdf_report: "Build a PDF from report sections.",
  export_csv: "Save a dataset as CSV.",
  export_json: "Save structured results as JSON.",
  export_markdown: "Save report text as Markdown.",
  validate_artifact: "Check an output file’s integrity and format.",
};
function toolGroup(t: { id: string; category: string }) {
  if (["list_input_files", "inspect_file"].includes(t.id))
    return "File inspection";
  if (t.id.startsWith("export_")) return "Data exports";
  if (t.id === "validate_artifact") return "Artifact validation";
  if (["group_data", "calculate_statistics"].includes(t.id))
    return "Numerical calculations";
  return (
    (
      {
        document: "Documents & text",
        dataset: "Dataset processing",
        math: "Numerical calculations",
        visualization: "Visualization",
        artifact: "Report generation",
      } as Record<string, string>
    )[t.category] || t.category
  );
}
function Agents() {
  const [query, search] = useState(""),
    [role, filter] = useState("");

  const [category, group] = useState("");
  const [chosen, select] = useState(0);
  const c = useLoad(api.caps);
  const [name, Icon, description] = roles[chosen];
  const [roleTitle, skills, responsibility] = profiles[name];
  const permissions = c.data?.tools.filter((t) =>
    t.roles.includes(name.toLowerCase()),
  );
  const matches =
    c.data?.tools.filter(
      (t) =>
        (!category || toolGroup(t) === category) &&
        (!role || t.roles.includes(role)) &&
        (t.id + " " + descriptions[t.id])
          .toLowerCase()
          .includes(query.trim().toLowerCase()),
    ) ?? [];
  return (
    <>
      <Process compact />
      <div className="profiles">
        {roles.map(([name, I, desc], i) => (
          <button
            className="panel"
            aria-pressed={chosen === i}
            onClick={() => select(i)}
            key={name}
          >
            <Sculpture i={i} />
            <I />
            <h3>
              {i + 1}. {name}
            </h3>
            <p>{desc}</p>
          </button>
        ))}
      </div>
      <div className="panel permissions" key={name} aria-live="polite">
        <div className="agentIntro">
          <span className="agentEmblem" aria-hidden>
            {name === "Manager" ? (
              <GitFork style={{ rotate: "180deg" }} />
            ) : (
              <Icon />
            )}
          </span>
          <div>
            <h3>{name} Agent</h3>
            <div className="roleTitle">{roleTitle}</div>
            <p>{description}</p>
            <ul>
              {skills.map((skill) => (
                <li key={skill}>{skill}</li>
              ))}
            </ul>
          </div>
        </div>
        <dl>
          <div>
            <dt>Tool permission</dt>
            <dd className="permissionsList">
              {permissions?.length
                ? permissions.map((t) => (
                    <code key={t.id} title={descriptions[t.id]}>
                      {t.id}
                    </code>
                  ))
                : permissions
                  ? "No direct tools"
                  : "Unavailable"}
            </dd>
          </div>
          <div>
            <dt>Responsibility</dt>
            <dd>{responsibility}</dd>
          </div>
        </dl>
      </div>
      <div className="registryHead">
        <div>
          <h2>Tool registry</h2>
          <p>
            Roles listed below have permission to use each tool. The application
            controls dispatch.
          </p>
        </div>
        <div className="row filters">
          <small aria-live="polite">
            {c.data
              ? matches.length + " of " + c.data.tools.length + " tools"
              : "—"}
          </small>
          <SearchField label="Search tools" value={query} change={search} />
          <Choice
            label="Filter roles"
            value={role}
            change={filter}
            options={[
              ["", "All roles"],
              ...roles.map(([n]): [string, string] => [n.toLowerCase(), n]),
            ]}
          />
          <Choice
            label="Filter categories"
            value={category}
            change={group}
            options={[
              ["", "All categories"],
              ...Array.from(
                new Set(c.data?.tools.map(toolGroup)),
                (n): [string, string] => [n, n],
              ),
            ]}
          />
        </div>
      </div>
      {c.data && !matches.length && (
        <p>No matching tools. Try another role or search.</p>
      )}
      <Notice {...c} />
      {c.data &&
        Object.entries(
          matches.reduce<
            Record<string, import("./services/api").Caps["tools"]>
          >((groups, t) => {
            const category = toolGroup(t);
            (groups[category] ??= []).push(t);
            return groups;
          }, {}),
        ).map(([group, tools]) => (
          <section key={group}>
            <h3>{group}</h3>
            {tools?.map((t) => (
              <details key={t.id}>
                <summary>
                  <code>{t.id}</code>
                </summary>
                {descriptions[t.id]} Allowed roles: {t.roles.join(", ")}
              </details>
            ))}
          </section>
        ))}
    </>
  );
}
function Status({ health }: { health: Health }) {
  const c = useLoad(api.caps),
    h = health.data;
  const [manual, request] = useState(false);
  const pending = health.pending || c.pending;
  const unavailable = !!(
    health.error ||
    c.error ||
    !h?.health ||
    !h.llm ||
    !c.data
  );
  const phase = !manual
    ? "idle"
    : pending
      ? "loading"
      : unavailable
        ? "error"
        : "success";
  const Icon = {
    idle: RefreshCw,
    loading: RefreshCw,
    error: AlertCircle,
    success: Check,
  }[phase];
  const checked = health.checkedAt;
  useEffect(() => {
    if (phase !== "success") return;
    const timer = setTimeout(() => request(false), 2000);
    return () => clearTimeout(timer);
  }, [phase]);
  return (
    <>
      <div className="between">
        <div>
          Local configuration · Read only
          <small>
            {checked
              ? "Last checked " + new Date(checked).toLocaleTimeString()
              : "Checking system…"}
          </small>
        </div>
        <button
          className={"refresh " + phase}
          disabled={pending}
          aria-live="polite"
          onClick={() => {
            request(true);
            health.retry();
            c.retry();
          }}
        >
          <Icon />
          {
            {
              idle: "Refresh status",
              loading: "Refreshing...",
              error: "Refresh failed",
              success: "Status updated",
            }[phase]
          }
        </button>
      </div>
      {phase === "error" && (
        <div role="alert" className="warning">
          Unable to refresh all system information. Select Refresh failed to
          retry.
        </div>
      )}
      <Notice {...health} />
      <Notice {...c} />
      <div className={"grid2 preferences " + phase}>
        <section
          className={
            h?.health?.status === "healthy" && h.llm?.configured
              ? "panel"
              : "panel unhealthy"
          }
        >
          <h3>System health</h3>
          <p>
            Backend · {h?.health?.status || "Unavailable"} {h?.health?.version}
          </p>
          <p>{h?.llm?.message || "Model unavailable"}</p>
        </section>
        <section className="panel">
          <h3>Switch appearance</h3>
          <p>Saved for this browser</p>
          <div className="row">
            {["Dark", "Light"].map((label) => (
              <button
                key={label}
                className={"select" + label}
                onClick={() => {
                  localStorage.theme = label.toLowerCase();
                  document.documentElement.classList.toggle(
                    "light",
                    label === "Light",
                  );
                }}
              >
                {label}
              </button>
            ))}
          </div>
        </section>
        <section className={h?.llm?.configured ? "panel" : "panel unhealthy"}>
          <h3>Active AI model</h3>
          <p>{h?.llm?.provider || "Unavailable"}</p>
          <strong>{h?.llm?.model || "Unavailable"}</strong>
        </section>
        <section className="panel">
          <h3>Supported files</h3>
          <p>CSV datasets, PDF documents, plain text and Markdown</p>
          <code>.csv · .pdf · .txt · .md</code>
        </section>
        <section className="panel">
          <h3>Runtime limits</h3>
          <p>One running mission at a time</p>
          {c.data && (
            <strong>
              {c.data.max_files} files · {c.data.max_mb} MB each ·{" "}
              {c.data.total_mb} MB total
            </strong>
          )}
        </section>
        <section className="panel limits">
          <h3>
            <Info />
            Application limitations
          </h3>
          <div>
            <History />
            <p>
              <strong>Session-based history</strong>History and download links
              expire when the backend restarts.
            </p>
          </div>
          <div>
            <FileSearch />
            <p>
              <strong>Supplied-source research</strong>Research is limited to
              supplied sources.
            </p>
          </div>
        </section>
      </div>
    </>
  );
}
function Overview({ history = false }: { history?: boolean }) {
  const list = useLoad(api.list, 4000),
    [query, set] = useState(""),
    [sort, order] = useState("new"),
    [filter, choose] = useState(""),
    all = list.data || [];
  const shown = all.filter(
    (m) =>
      (!filter || m.status === filter) &&
      m.objective.toLowerCase().includes(query.toLowerCase()),
  );
  shown.sort(
    (a, b) =>
      (Date.parse(b.created_at) - Date.parse(a.created_at)) *
      (sort === "new" ? 1 : -1),
  );
  const states = Array.from(new Set(all.map((m) => m.status)));
  return (
    <>
      <Notice {...list} />
      {!history && (
        <>
          <div className="grid4">
            {(
              [
                [Layers, "Total missions", all.length],
                [
                  CheckCircle,
                  "Completed",
                  all.filter((m) => m.status === "completed").length,
                ],
                [
                  Clock,
                  "Active",
                  all.filter((m) => active(m.status) && m.status !== "created")
                    .length,
                ],
                [
                  AlertCircle,
                  "Needs review",
                  all.filter((m) =>
                    [
                      "partially_completed",
                      "failed",
                      "needs_clarification",
                      "awaiting_tools",
                    ].includes(m.status),
                  ).length,
                ],
              ] as const
            ).map(([I, n, v]) => (
              <article className="panel" key={n}>
                <I />
                <small>{n}</small>
                <h2>{list.data ? v : "—"}</h2>
              </article>
            ))}
          </div>
          <h3>Quick start</h3>
          <div className="grid2">
            {["Analyze a CSV dataset", "Research a PDF document"].map(
              (n, i) => (
                <Link
                  className="panel line"
                  key={n}
                  to={"/new?template=" + (i ? "pdf" : "csv")}
                >
                  {i ? <FileSearch /> : <Database />}
                  {n}
                  <ArrowRight />
                </Link>
              ),
            )}
          </div>
        </>
      )}
      <div className="between">
        <h3>{history ? "All missions" : "Recent missions"}</h3>
        {!history && <Link to="/history">View history →</Link>}
      </div>
      {history && (
        <>
          <p>Session history clears when the backend restarts.</p>
          <div className="row">
            <SearchField label="Search objectives" value={query} change={set} />
            <Choice
              label="Filter status"
              value={filter}
              change={choose}
              options={[
                ["", "All statuses"],
                ...states.map((s): [string, string] => [
                  s,
                  s.replaceAll("_", " ").replace(/^./, (v) => v.toUpperCase()),
                ]),
              ]}
            />
            <Choice
              label="Sort by date"
              value={sort}
              change={order}
              options={[
                ["new", "Newest first"],
                ["old", "Oldest first"],
              ]}
            />
          </div>
        </>
      )}
      <section className="panel">
        {list.data && !shown.length && (
          <div className="empty">
            <Activity />
            <h3>
              {all.length ? "No matching missions" : "Your workspace is ready"}
            </h3>
            <p>
              {all.length
                ? "Change the search or status filter."
                : "Start a mission to follow your agents here."}
            </p>
            <Link className="btn primary" to="/new">
              New mission
            </Link>
          </div>
        )}
        {!!shown.length && (
          <div className="scroll">
            <table className="ledger">
              <thead>
                <tr>
                  {[
                    "Objective",
                    "Created",
                    "Status",
                    "Tasks done",
                    "Files",
                    "Duration",
                    "Action",
                  ].map((h) => (
                    <th key={h}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {shown.slice(0, history ? undefined : 5).map((m) => (
                  <MissionRow m={m} key={m.mission_id} />
                ))}
              </tbody>
            </table>
          </div>
        )}
      </section>
      {!history && (
        <>
          <h3>Mission distribution</h3>
          <div className="distribution">
            {states.map((s) => (
              <i
                key={s}
                className={s}
                style={{ flex: all.filter((m) => m.status === s).length }}
              />
            ))}
          </div>
          <div className="row">
            {states.length
              ? states.map((s) => (
                  <span key={s}>
                    <Badge s={s} /> {all.filter((m) => m.status === s).length}
                  </span>
                ))
              : "No activity yet"}
          </div>
          <h3>Agent roster</h3>
          <Roster />
        </>
      )}
    </>
  );
}
function Duration({ id }: { id: string }) {
  const result = useLoad(useCallback(() => api.result(id), [id]));
  const events = result.data?.events;
  const start = events?.find((e) => e.event_type === "mission_started"),
    last = events?.at(-1);
  return (
    <>
      {result.error
        ? "Unavailable"
        : !events
          ? "Loading…"
          : start && last
            ? Math.max(
                0,
                Math.round(
                  (Date.parse(last.timestamp) - Date.parse(start.timestamp)) /
                    1000,
                ),
              ) + " s"
            : "—"}
    </>
  );
}
function MissionRow({ m }: { m: Mission }) {
  const href =
    "/mission/" + m.mission_id + (active(m.status) ? "" : "/results");
  return (
    <tr>
      <td>
        <Link
          to={"/mission/" + m.mission_id + (active(m.status) ? "" : "/results")}
        >
          <span title={m.objective}>{m.objective}</span>
        </Link>
      </td>
      <td>
        {new Date(m.created_at).toLocaleString(undefined, {
          month: "short",
          day: "numeric",
          hour: "numeric",
          minute: "2-digit",
        })}
      </td>
      <td>
        <Badge s={m.status} />
      </td>
      <td>
        {m.task_counts.completed || 0} /{" "}
        {Object.values(m.task_counts).reduce((a, b) => a + b, 0)}
      </td>
      <td>{m.artifact_count}</td>
      <td>{active(m.status) ? "—" : <Duration id={m.mission_id} />}</td>
      <td>
        <Link to={href}>
          Open <ChevronRight />
        </Link>
      </td>
    </tr>
  );
}
export function Badge({ s }: { s: string }) {
  return <span className={"badge " + s}>{s.replaceAll("_", " ")}</span>;
}
export function Notice({
  error,
  data,
  retry,
}: {
  error: string;
  data: unknown;
  retry: () => void;
}) {
  return error ? (
    <div className="warning" role="alert">
      {error} <button onClick={retry}>Retry</button>
    </div>
  ) : !data ? (
    <p className="skeleton">Connecting…</p>
  ) : null;
}
export function Roster({
  current,
  done,
}: {
  current?: string;
  done?: Set<string>;
}) {
  return (
    <div className="roster">
      {roles.map(([name, I, desc]) => (
        <div
          title={desc}
          key={name}
          className={
            name.toLowerCase() === current
              ? "working"
              : done?.has(name.toLowerCase())
                ? "done"
                : ""
          }
        >
          <I />
          {name}
        </div>
      ))}
    </div>
  );
}
function Shell() {
  const loc = useLocation(),
    health = useLoad(api.health, 12000),
    [open, toggle] = useState(false),
    [compact, fold] = useState(false),
    { id } = useParams();
  useEffect(() => {
    const wide = matchMedia("(min-width:961px)");
    function close() {
      toggle(false);
    }
    wide.addEventListener("change", close);
    if (open)
      document.querySelector<HTMLButtonElement>("aside .mobile")?.focus();
    return () => wide.removeEventListener("change", close);
  }, [open]);
  const results = loc.pathname.endsWith("/results");
  const title =
    nav.find((n) => n[0] === loc.pathname)?.[1] ||
    (results ? "Mission results" : "Live workspace");
  useEffect(() => {
    window.scrollTo({ top: 0, behavior: "instant" });
  }, [loc.pathname]);
  return (
    <div
      className={"shell " + (compact ? "compact" : "")}
      onKeyDown={(e) => {
        if (e.key === "Escape") toggle(false);
      }}
    >
      {open && (
        <button
          className="shade"
          aria-label="Close menu"
          onClick={() => toggle(false)}
        />
      )}
      <aside className={open ? "open" : ""}>
        <Brand />
        <button
          className="fold"
          aria-label="Toggle sidebar"
          onClick={() => fold(!compact)}
        >
          <PanelLeft />
        </button>
        <button className="mobile" onClick={() => toggle(false)}>
          Close menu
        </button>
        {nav.map(([url, n, I]) => (
          <NavLink
            title={n}
            aria-label={n}
            key={url}
            to={url}
            onClick={() => toggle(false)}
          >
            <I />
            <span>{n}</span>
          </NavLink>
        ))}
        <Link
          to="/settings"
          aria-label="Local system"
          onClick={() => toggle(false)}
          className="bottom"
        >
          <Server />
          <span>Local system</span>
          <Lights health={health} />
        </Link>
        <Theme />
      </aside>
      <div
        className="body"
        ref={(node) => {
          if (node) node.inert = open;
        }}
      >
        <header>
          <button
            className="mobile"
            aria-expanded={open}
            aria-label="Menu"
            onClick={() => toggle(!open)}
          >
            {open ? <X /> : <Menu />}
          </button>
          <div className="heading">
            <small className="eyebrow">Champagne Intelligence</small>
            <h2>{title}</h2>
          </div>
          <Link className="btn primary" to="/new" aria-label="New mission">
            <Plus />
            <span>New mission</span>
          </Link>
        </header>
        <main
          className={
            id ? (results ? "results" : "live") : loc.pathname.slice(1)
          }
          key={loc.pathname + loc.search}
        >
          {health.data && health.data.health?.status !== "healthy" && (
            <div className="warning">
              {health.data.health
                ? "Backend status: " + health.data.health.status
                : "Backend unavailable. Start FastAPI on the configured address."}{" "}
              <button onClick={health.retry}>Retry</button>
            </div>
          )}
          {health.data?.health &&
            (health.data.llm?.provider !== "ollama" ||
              !health.data.llm.configured) && (
              <div className="warning">
                Local model unavailable.{" "}
                <Link to="/settings">Check status</Link>
              </div>
            )}
          {id ? (
            <Workspace id={id} results={results} />
          ) : loc.pathname === "/new" ? (
            <Create />
          ) : loc.pathname === "/agents" ? (
            <Agents />
          ) : loc.pathname === "/settings" ? (
            <Status health={health} />
          ) : (
            <Overview history={loc.pathname === "/history"} />
          )}
        </main>
      </div>
    </div>
  );
}
export default function App() {
  return (
    <Routes>
      <Route path="/" element={<Landing />} />
      {[...nav.map((n) => n[0]), "/mission/:id", "/mission/:id/results"].map(
        (path) => (
          <Route key={path} path={path} element={<Shell />} />
        ),
      )}
      <Route
        path="*"
        element={
          <Link className="btn" to="/">
            Return home
          </Link>
        }
      />
    </Routes>
  );
}
