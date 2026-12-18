import { Process } from "./Process";
import { useId, useState, useEffect } from "react";
import { Link, useNavigate } from "react-router-dom";
import {
  ChevronRight,
  Network,
  ShieldCheck,
  FileText,
  ChartColumn,
  Atom,
  Code,
  Server,
  Cpu,
  Brain,
  ArrowRight,
  Sun,
  Moon,
  Play,
} from "lucide-react";
import { roles } from "./roles";
import { Brand } from "./App";
export function Theme() {
  return (
    <button
      className="theme"
      aria-label="Change theme"
      title="Change theme"
      onClick={() => {
        localStorage.theme = document.documentElement.classList.toggle("light")
          ? "light"
          : "dark";
      }}
    >
      <Moon className="moon" />
      <Sun className="sun" />
    </button>
  );
}
export function Sculpture({ i = 0 }: { i?: number }) {
  const id = useId(),
    metal = "url(#" + id + ")";
  return (
    <svg className="art" viewBox="-120 -120 240 240" aria-hidden="true">
      <defs>
        <linearGradient id={id} x2=".9" y2=".55">
          {[
            "#683414",
            "#ffc977",
            "#fff5d8",
            "#b86b27",
            "#482313",
            "#fbba57",
            "#fff3cf",
            "#804325",
          ].map((color, n) => (
            <stop key={n} offset={n / 7} stopColor={color} />
          ))}
        </linearGradient>
        <radialGradient id={"s" + id} cx=".3" cy=".2" r=".85">
          <stop stopColor="#fff4cc" />
          <stop offset=".27" stopColor="#eab669" />
          <stop offset=".73" stopColor="#925021" />
          <stop offset="1" stopColor="#351911" />
        </radialGradient>
      </defs>
      <g fill={"url(#s" + id + ")"} stroke={metal} strokeWidth="2">
        {
          [
            <g>
              <circle r="45" />
              {[0, 60, 120].map((d) => (
                <g key={d} transform={"rotate(" + d + ")"}>
                  <ellipse rx="108" ry="52" fill="none" strokeWidth="9" />
                  <ellipse rx="108" ry="47" fill="none" stroke="#ffebbe" />
                  <circle cx="106" r="10" />
                </g>
              ))}
            </g>,
            <g>
              {[35, 0, -35].map((y) => (
                <g key={y} transform={"translate(0 " + y + ")"}>
                  <path fill={metal} d="M-90 0V14L0 59 90 14V0" />
                  <path d="M-90 0L0-45 90 0 0 45Z" />
                </g>
              ))}
            </g>,
            <g transform="rotate(32) scale(.78 1)">
              <circle r="76" strokeWidth="43" fill="none" />
              <circle r="64" strokeWidth="15" fill="none" />
              {Array.from({ length: 36 }, (_, k) => (
                <path
                  key={k}
                  transform={"rotate(" + 10 * k + ")"}
                  d="M0-96v13"
                  stroke="#462714"
                />
              ))}
            </g>,
            <g>
              <path d="M0-97L-93 52 0 94 90 42Z" />
              <path fill={metal} d="M0-97L0 94 90 42Z" />
              <path fill="#68391e" d="M-93 52L0 33 90 42 0 94Z" />
            </g>,
            <g fill="none" strokeWidth="5">
              {[80, 49].map((x) => (
                <path
                  key={x}
                  transform={"scale(" + x / 80 + ")"}
                  d="M0-94L80-48V48L0 94-80 48V-48ZM0 94V0L80-48M0 0L-80-48M0-94V0"
                />
              ))}
            </g>,
            <g transform="rotate(15)">
              {[20, 0, -20].map((x) => (
                <g key={x} transform={"translate(" + x + " " + x / 2 + ")"}>
                  <path d="M-53-78H24L54-48V78H-53Z" />
                  <path
                    fill={metal}
                    d="M24-78V-48H54M-34-15H34M-34 7H34M-34 29H15"
                    strokeWidth="5"
                  />
                </g>
              ))}
            </g>,
          ][i]
        }
      </g>
    </svg>
  );
}
export function NetworkArt({
  selected,
  onSelect,
}: {
  selected: number;
  onSelect: (n: number) => void;
}) {
  return (
    <div className="network">
      <Sculpture i={selected} />
      {roles.map(([name, I], i) => (
        <button
          key={name}
          aria-label={name}
          title={name}
          aria-pressed={selected === i}
          style={{
            left: 50 + 43 * Math.sin((i * Math.PI) / 3) + "%",
            top: 50 - 43 * Math.cos((i * Math.PI) / 3) + "%",
            animationDelay: 0.32 + i * 0.09 + "s",
          }}
          onClick={() => onSelect(i)}
        >
          <I />
        </button>
      ))}
    </div>
  );
}
export function Landing() {
  const [agent, pick] = useState(0);
  const [i, set] = useState(0),
    [goal, edit] = useState(""),
    go = useNavigate();
  useEffect(() => {
    const observer = new IntersectionObserver((es) =>
      es.forEach((e) => {
        e.target.classList.toggle("onscreen", e.isIntersecting);
        if (e.isIntersecting) e.target.classList.add("seen");
      }),
    );
    document
      .querySelectorAll(".landing section")
      .forEach((el) => observer.observe(el));
    return () => observer.disconnect();
  }, []);
  return (
    <div className="landing">
      <header>
        <Brand />
        <SectionLinks />
        <Theme />
        <Link className="btn" to="/dashboard">
          Open workspace <ArrowRight />
        </Link>
      </header>
      <main>
        <section className="hero" id="overview">
          <svg
            className="waves"
            viewBox="0 0 1200 180"
            preserveAspectRatio="none"
            aria-hidden="true"
          >
            {Array.from({ length: 28 }, (_, n) => (
              <path
                key={n}
                d={
                  "M0 " +
                  (84 + n * 3) +
                  " Q220 " +
                  (5 + n * 5) +
                  " 510 " +
                  (112 + n) +
                  " T935 " +
                  (100 - n) +
                  " T1250 " +
                  (60 + n * 4)
                }
                stroke="currentColor"
                strokeWidth=".7"
                fill="none"
              />
            ))}
          </svg>
          <div className="copy">
            <div className="eyebrow">Champagne Intelligence</div>
            <h1>
              <span>Six minds.</span> <span>One mission.</span>
            </h1>
            <p>
              Six specialized AI agents working together to turn your objectives
              into verified results.
            </p>
            <div className="row">
              <Link className="btn primary" to="/new">
                Create a mission <ArrowRight />
              </Link>
              <a className="row" href="#workflow">
                <Play /> See how it works
              </a>
            </div>
          </div>
          <div className="stage">
            <NetworkArt selected={i} onSelect={set} />
          </div>
          <div className="demo panel">
            <small>Demonstration</small>
            <h3>Mission execution</h3>
            {roles.map(([name, I], n) => (
              <button key={name} aria-pressed={i === n} onClick={() => set(n)}>
                <I />
                {name}
                <small>
                  {
                    [
                      "Plan",
                      "Research",
                      "Calculate",
                      "Review",
                      "Verify",
                      "Publish",
                    ][n]
                  }
                </small>
              </button>
            ))}
          </div>
        </section>
        <div className="strip">
          {[
            ["6 agents", "One coordinated team"],
            ["18 tools", "Deterministic operations"],
            ["Local AI", "Powered by Ollama"],
          ].map(([t, d]) => (
            <div key={t}>
              <h3>{t}</h3>
              <small>{d}</small>
            </div>
          ))}
        </div>
        <section id="agents">
          <div className="eyebrow">Meet the team</div>
          <h2>Six perspectives.</h2>
          <div className="showcase">
            <div className="chooser">
              {roles.map(([name, I], index) => (
                <button
                  key={name}
                  aria-label={name}
                  aria-pressed={index === agent}
                  onClick={() => pick(index)}
                >
                  <I />
                  {name}
                  <ChevronRight />
                </button>
              ))}
            </div>
            <div className="exhibit">
              {roles.map(([name], index) => (
                <div key={name} aria-hidden={agent !== index}>
                  <Sculpture i={index} />
                </div>
              ))}
            </div>
            <div className="biography" aria-live="polite">
              <small>0{agent + 1} / 06</small>
              <h3>{roles[agent][0]}</h3>
              <p>{roles[agent][2]}</p>
              <strong>
                {
                  [
                    "Task planning · Dependencies",
                    "PDF extraction · Source citations",
                    "CSV analysis · Calculations",
                    "Quality review · Issue detection",
                    "Evidence checks · Artifact validation",
                    "Report writing · PDF delivery",
                  ][agent]
                }
              </strong>
            </div>
          </div>
        </section>
        <section id="workflow">
          <div className="eyebrow">How it works · Illustration</div>
          <h2>From objective to evidence.</h2>
          <Process />
        </section>
        <section id="capabilities">
          <div className="eyebrow">Practical applications</div>
          <h2>Work with your own files.</h2>
          <div className="grid4">
            {[
              [
                "Dataset analysis",
                "Compare revenue by product and identify the highest total.",
                "/new?template=csv",
              ],
              [
                "Document research",
                "Summarize a PDF with page references for each finding.",
                "/new?template=pdf",
              ],
              [
                "Evidence verification",
                "Check grouped totals and rankings against the original CSV.",
                "/new",
              ],
              [
                "Automated reporting",
                "Turn findings from a supplied document into a PDF report.",
                "/new",
              ],
            ].map(([title, desc, url], j) => (
              <Link
                className="panel usecase"
                key={title}
                to={url}
                state={{
                  goal:
                    j === 2
                      ? "Calculate total revenue and revenue by product from the uploaded sales dataset. Identify the highest-revenue product."
                      : "Summarize the supplied document with source references and generate a PDF report.",
                }}
              >
                <Sculpture i={[2, 1, 4, 5][j]} />
                <h3>{title}</h3>
                <p>{desc}</p>
                <strong>
                  Start mission setup <ArrowRight />
                </strong>
              </Link>
            ))}
          </div>
          <Link className="btn" to="/agents">
            Explore 18 deterministic tools <ArrowRight />
          </Link>
        </section>
        <section className="figures">
          <div>
            <div className="eyebrow">Verified example · sales_demo.csv</div>
            <h2>Follow the figures.</h2>
            <p>
              ORCHESTRA recalculates totals and rankings from the uploaded CSV.
              Comparing those figures with tool results catches mismatched
              amounts before publication.
            </p>
            <div className="row">
              <FileText /> PDF report <ChartColumn /> Comparison chart
            </div>
            <small>Illustrative deliverables from a previous mission</small>
          </div>
          <div className="panel">
            <small>Verified revenue · Example</small>
            <h3>272,500</h3>
            {(
              [
                ["Laptop", 250000],
                ["Keyboard", 13500],
                ["Mouse", 9000],
              ] as const
            ).map(([label, value]) => (
              <div className="sample" key={label}>
                {label}
                <div>
                  <i style={{ width: value / 2500 + "%" }} />
                </div>
                <strong>{value.toLocaleString("en-US")}</strong>
              </div>
            ))}
            <div className="row">
              <ShieldCheck /> Source checked · Group totals matched · Ranking
              confirmed
            </div>
          </div>
        </section>
        <section className="stack">
          <small className="eyebrow">Technology</small>
          {[
            "React",
            "TypeScript",
            "FastAPI",
            "LangGraph",
            "Ollama",
            "Qwen",
          ].map((name, j) => {
            const Icon = [Atom, Code, Server, Network, Cpu, Brain][j];
            return (
              <strong key={name}>
                <Icon />
                {name}
              </strong>
            );
          })}
        </section>
        <section className="ending">
          <h2>What's your mission?</h2>
          <form
            onSubmit={(e) => {
              e.preventDefault();
              go("/new", { state: { goal } });
            }}
          >
            <input
              aria-label="Mission objective"
              placeholder="Describe your objective"
              maxLength={6000}
              value={goal}
              onChange={(e) => edit(e.target.value)}
            />
            <button className="primary">
              Create <ArrowRight />
            </button>
          </form>
          <div>ORCHESTRA</div>
          <footer>
            <a href="#overview">Back to top ↑</a>
            <a href="#agents">Agents</a>
            <Link to="/dashboard">Open workspace →</Link>
          </footer>
        </section>
      </main>
    </div>
  );
}

const links = [
  ["overview", "Overview"],
  ["agents", "Agents"],
  ["workflow", "How it works"],
  ["capabilities", "Capabilities"],
];
function SectionLinks() {
  const [active, set] = useState("overview");
  useEffect(() => {
    const header = document.querySelector(".landing header")!;
    const sections = links.map(([id]) => document.getElementById(id)!);
    function update() {
      const offset = header.getBoundingClientRect().bottom + 20;
      set(
        sections.filter((el) => el.getBoundingClientRect().top <= offset).at(-1)
          ?.id || "overview",
      );
    }
    const resize = new ResizeObserver(() => {
      header.parentElement?.style.setProperty(
        "--anchor-offset",
        header.getBoundingClientRect().height + 6 + "px",
      );
      update();
    });
    resize.observe(header);
    update();
    window.addEventListener("scroll", update, { passive: true });
    window.addEventListener("resize", update);
    return () => {
      resize.disconnect();
      window.removeEventListener("scroll", update);
      window.removeEventListener("resize", update);
    };
  }, []);
  return (
    <nav aria-label="Landing sections">
      {links.map(([id, name]) => (
        <a
          key={id}
          href={"#" + id}
          aria-current={id === active ? "location" : undefined}
        >
          {name}
        </a>
      ))}
    </nav>
  );
}
