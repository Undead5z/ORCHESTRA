import {
  Target,
  Flag,
  ListOrdered,
  Network,
  ShieldCheck,
  type LucideIcon,
} from "lucide-react";
import { roles } from "./roles";
function Stage({
  name,
  icon: Icon,
  action,
}: {
  name: string;
  icon: LucideIcon;
  action: string;
}) {
  return (
    <div className="step">
      <Icon aria-hidden />
      <strong>{name}</strong>
      <small>{action}</small>
    </div>
  );
}
export function Process({ compact = false }: { compact?: boolean }) {
  const stages = [
    <Stage name="Objective" icon={Target} action="Input" />,
    ...roles.map(([name, icon], i) => (
      <Stage
        key={name}
        name={name}
        icon={icon}
        action={
          ["Plan", "Extract", "Calculate", "Review", "Validate", "Report"][i]
        }
      />
    )),
    <Stage name="Outcome" icon={Flag} action="Result" />,
  ];
  return (
    <div className={"process " + (compact ? "compactFlow" : "overviewFlow")}>
      {!compact && (
        <div className="principles">
          {(
            [
              [
                Network,
                "Dynamic delegation",
                "The Manager selects one or both workers.",
              ],
              [
                ListOrdered,
                "Sequential execution",
                "Tasks run as their dependencies are satisfied.",
              ],
              [
                ShieldCheck,
                "Evidence-backed outcomes",
                "Missing evidence can leave the outcome unresolved.",
              ],
            ] as const
          ).map(([Icon, title, body]) => (
            <div key={title}>
              <Icon />
              <h3>{title}</h3>
              <p>{body}</p>
            </div>
          ))}
        </div>
      )}
      <ol aria-label="Illustrative mission stages">
        {[
          stages[0],
          stages[1],
          <div className="fork">
            {stages[2]}
            <small>One or both</small>
            {stages[3]}
          </div>,
          ...stages.slice(4),
        ].map((stage, i) => (
          <li key={i}>{stage}</li>
        ))}
      </ol>
      {compact && (
        <p>
          LangGraph schedules eligible tasks sequentially. Each worker receives
          the results of its approved operations.
        </p>
      )}
    </div>
  );
}
