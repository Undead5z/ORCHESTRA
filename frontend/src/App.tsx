import { useEffect, useState } from "react";
import {
  Link,
  NavLink,
  Route,
  Routes,
  useLocation,
  useParams,
} from "react-router-dom";
import {
  Network,
  Search,
  Terminal,
  ScanEye,
  ShieldCheck,
  FileText,
  ArrowRight,
  LayoutDashboard,
  Plus,
  History,
  Settings,
  Menu,
  X,
  Sun,
  Moon,
  Server,
  Database,
  ChartColumn,
  FileSearch,
  Download,
  Activity,
  RefreshCw,
  ChevronRight,
  Layers,
  CheckCircle,
  Clock,
  AlertCircle,
  Workflow,
} from "lucide-react";
import { api, useLoad, active, type Mission } from "@/services/api";
import { Create, Workspace } from "./Mission";

const roles = [
  [
    "Manager",
    Network,
    "Plans the mission, sets requirements and assigns tasks.",
  ],
  [
    "Researcher",
    Search,
    "Reads supplied documents and cites evidence by page.",
  ],
  ["Executor", Terminal, "Runs approved calculations and data operations."],
  ["Critic", ScanEye, "Reviews the work and identifies gaps or errors."],
  ["Verifier", ShieldCheck, "Checks mandatory requirements against evidence."],
  ["Reporter", FileText, "Structures the findings for review and delivery."],
] as const;
const nav = [
  ["/dashboard", "Overview", LayoutDashboard],
  ["/new", "New mission", Plus],
  ["/history", "Mission history", History],
  ["/agents", "Agents & tools", Network],
  ["/settings", "Settings", Settings],
] as const;
function Mark() {
  return (
    <svg viewBox="0 0 64 64" className="mark" aria-hidden="true">
      {roles.map(([n], i) => (
        <g key={n} transform={"rotate(" + i * 60 + " 32 32)"}>
          <path
            d="M32 8L53 20 32 32Z"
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
function Brand() {
  return (
    <Link to="/" className="brand">
      <Mark />
      ORCHESTRA
    </Link>
  );
}
function Orbit() {
  return (
    <div className="orbit" aria-label="Six coordinated agents">
      <svg viewBox="0 0 500 500" className="tracks">
        {[78, 127, 188, 223].map((r) => (
          <circle key={r} cx="250" cy="250" r={r} />
        ))}
        {roles.map(([n], i) => (
          <g key={n} transform={"rotate(" + i * 60 + " 250 250)"}>
            <path d="M250 250 Q215 158 250 62 L413 156" />
            <circle cx="250" cy="123" r="3" fill="#6ba6ff" />
          </g>
        ))}
        <g className="spin">
          <circle cx="250" cy="27" r="4" fill="#8bbcff" />
          <circle cx="250" cy="473" r="3" fill="#967aff" />
        </g>
      </svg>
      <div className="hub">
        <Mark />
      </div>
      {roles.map(([n, I], i) => (
        <div
          className="sat"
          key={n}
          style={{
            left:
              50 + 32.6 * Math.round(Math.sin((i * Math.PI) / 3) * 1.15) + "%",
            top: 50 - 37.6 * Math.cos((i * Math.PI) / 3) + "%",
          }}
        >
          <I />
          {n}
        </div>
      ))}
    </div>
  );
}
function Landing() {
  return (
    <div className="landing">
      <header>
        <Brand />
        <nav>
          <a href="#workflow">How it works</a>
          <Link to="/agents">Agents</Link>
          <a href="#capabilities">Capabilities</a>
        </nav>
        <Link className="btn" to="/dashboard">
          Mission Control <ArrowRight />
        </Link>
      </header>
      <main>
        <section className="hero">
          <div>
            <div className="eyebrow">
              <span className="pulse" /> MULTI-AGENT DIGITAL WORKFORCE
            </div>
            <h1>
              One objective.
              <br />
              Six intelligent
              <br className="narrow" /> agents.
              <br />
              <em>Real results.</em>
            </h1>
            <p>
              Turn a single objective into coordinated work. Six specialized AI
              agents analyze your files, check the evidence and deliver
              downloadable reports.
            </p>
            <div className="row">
              <Link className="btn primary" to="/new">
                Start a mission <ArrowRight />
              </Link>
              <Link className="btn" to="/agents">
                <Network /> Explore agents
              </Link>
            </div>
          </div>
          <Orbit />
        </section>
        <div className="strip" id="capabilities">
          {(
            [
              [Database, "Dataset analysis", "CSV statistics and comparisons"],
              [FileSearch, "Document research", "Findings with page citations"],
              [
                ChartColumn,
                "Data visualization",
                "Downloadable comparison charts",
              ],
              [Download, "PDF reporting", "Structured evidence reports"],
            ] as const
          ).map(([I, title, desc]) => (
            <article key={title}>
              <I />
              <div>
                <strong>{title}</strong>
                <small>{desc}</small>
              </div>
            </article>
          ))}
        </div>
        <section id="workflow">
          <div className="eyebrow">HOW IT WORKS</div>
          <h2>From objective to evidence</h2>
          <div className="grid3">
            {[
              "Describe your goal and attach a CSV, PDF, text or Markdown file.",
              "LangGraph routes tasks to specialized agents using approved local tools.",
              "Review citations, warnings and results before downloading your files.",
            ].map((t, i) => (
              <article className="panel" key={t}>
                <b>0{i + 1}</b>
                <p>{t}</p>
              </article>
            ))}
          </div>
          <p>
            Inference runs locally with Ollama. Research uses the material you
            supply. Findings can require review.
          </p>
        </section>
      </main>
      <footer>
        <Brand />
        <Link to="/settings">System status →</Link>
      </footer>
    </div>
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
                      : health.data.health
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
                        : health.data.health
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
function Agents() {
  const c = useLoad(api.caps);
  return (
    <>
      <div className="panel flow">
        <Workflow />
        Manager → Researcher or Executor → Critic → Verifier → Reporter
      </div>
      <p>
        LangGraph schedules eligible tasks sequentially. Each worker receives
        the results of its approved operations.
      </p>
      <div className="grid3">
        {roles.map(([name, I, desc], i) => (
          <article className="panel" key={name}>
            <I />
            <h3>
              {i + 1}. {name}
            </h3>
            <p>{desc}</p>
          </article>
        ))}
      </div>
      <h2>Tool registry</h2>
      <p>
        Roles listed below have permission to use each tool. The application
        controls dispatch.
      </p>
      <Notice {...c} />
      {[
        "Documents",
        "Datasets",
        "Calculations",
        "Visualization",
        "Reports & exports",
        "Validation",
      ].map((n, i) => (
        <section key={n}>
          {c.data && (
            <>
              <h3>{n}</h3>
              {c.data.tools
                .filter(
                  (t) =>
                    (t.id === "validate_artifact"
                      ? 5
                      : [
                          "document",
                          "dataset",
                          "math",
                          "visualization",
                          "artifact",
                        ].indexOf(t.category)) === i,
                )
                .map((t) => (
                  <div className="line" key={t.id}>
                    <code>{t.id}</code>
                    <small>{t.roles.join(" · ")}</small>
                  </div>
                ))}
            </>
          )}
        </section>
      ))}
    </>
  );
}
function Status({ health }: { health: Health }) {
  const c = useLoad(api.caps),
    h = health.data;
  return (
    <section className="panel">
      <div className="between">
        <h3>Local system</h3>
        <button
          onClick={() => {
            health.retry();
            c.retry();
          }}
        >
          <RefreshCw /> Refresh status
        </button>
      </div>
      <Notice {...health} />
      {h &&
        Object.entries({
          Backend: h.health?.status || "Offline",
          Version: h.health?.version,
          Provider: h.llm?.provider,
          Model: h.llm?.model,
          Availability: h.llm?.message || "Unavailable",
          Formats: "CSV, PDF, TXT, MD",
          Limits:
            c.data &&
            c.data.max_files +
              " files · " +
              c.data.max_mb +
              " MB each · " +
              c.data.total_mb +
              " MB total",
        }).map(([k, v]) => (
          <div className="line" key={k}>
            {k}
            <strong>{v || "Unavailable"}</strong>
          </div>
        ))}
      <p>
        One mission runs at a time. History and download links expire when the
        backend restarts. Research is limited to supplied sources.
      </p>
    </section>
  );
}
function Overview({ history = false }: { history?: boolean }) {
  const list = useLoad(api.list, 4000),
    [query, set] = useState(""),
    [filter, choose] = useState(""),
    all = list.data || [];
  const shown = all.filter(
    (m) =>
      (!filter || m.status === filter) &&
      m.objective.toLowerCase().includes(query.toLowerCase()),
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
            <input
              type="search"
              placeholder="Search objectives"
              aria-label="Search objectives"
              value={query}
              onChange={(e) => set(e.target.value)}
            />
            <select
              aria-label="Filter status"
              onChange={(e) => choose(e.target.value)}
            >
              <option value="">All statuses</option>
              {states.map((s) => (
                <option value={s} key={s}>
                  {s.replaceAll("_", " ")}
                </option>
              ))}
            </select>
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
        {shown.slice(0, history ? undefined : 5).map((m) => (
          <MissionRow m={m} key={m.mission_id} />
        ))}
      </section>
      {!history && (
        <>
          <h3>Mission distribution</h3>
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
function MissionRow({ m }: { m: Mission }) {
  return (
    <Link
      className="line"
      to={"/mission/" + m.mission_id + (active(m.status) ? "" : "/results")}
    >
      <div>
        {m.title}
        <small>
          {new Date(m.created_at).toLocaleString()} ·{" "}
          {m.task_counts.completed || 0} completed tasks · {m.artifact_count}{" "}
          files
        </small>
      </div>
      <Badge s={m.status} />
      <ChevronRight />
    </Link>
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
    <p>Connecting…</p>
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
    [light, theme] = useState(localStorage.theme === "light"),
    { id } = useParams();
  const results = loc.pathname.endsWith("/results");
  const title =
    nav.find((n) => n[0] === loc.pathname)?.[1] ||
    (results ? "Mission results" : "Live workspace");
  useEffect(() => {
    window.scrollTo(0, 0);
  }, [loc.pathname]);
  return (
    <div
      className={"shell " + (light ? "light" : "")}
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
        {nav.map(([url, n, I]) => (
          <NavLink key={url} to={url} onClick={() => toggle(false)}>
            <I />
            {n}
          </NavLink>
        ))}
        <Link to="/settings" className="bottom">
          <Server />
          Local system
          <Lights health={health} />
        </Link>
      </aside>
      <div className="body">
        <header>
          <button
            className="mobile"
            aria-label="Menu"
            onClick={() => toggle(!open)}
          >
            {open ? <X /> : <Menu />}
          </button>
          <h2>{title === "Overview" ? "Mission Control" : title}</h2>
          <Lights health={health} />
          <button
            aria-label="Change theme"
            onClick={() => {
              localStorage.theme = light ? "dark" : "light";
              theme(!light);
            }}
          >
            {light ? <Moon /> : <Sun />}
          </button>
          <Link className="btn primary" to="/new" aria-label="New mission">
            <Plus />
            <span>New mission</span>
          </Link>
        </header>
        <main key={loc.pathname + loc.search}>
          {health.data && !health.data.health && (
            <div className="warning">
              Backend unavailable. Start FastAPI on the configured address.{" "}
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
