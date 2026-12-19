import { useId, useState, type ReactNode } from "react";
import { ChevronDown, Layers, type LucideIcon } from "lucide-react";
export function Disclosure({
  title,
  hint,
  children,
  initial = false,
  icon: Icon = Layers,
}: {
  title: string;
  hint: string;
  children: ReactNode;
  initial?: boolean;
  icon?: LucideIcon;
}) {
  const id = useId(),
    [open, set] = useState(initial);
  return (
    <div className="disclosure">
      <button
        type="button"
        aria-expanded={open}
        aria-controls={id}
        onClick={() => set(!open)}
      >
        <Icon />
        <span>
          {title}
          <small>{hint}</small>
        </span>
        <ChevronDown />
      </button>
      <div
        id={id}
        aria-hidden={!open}
        ref={(node) => {
          if (node) node.inert = !open;
        }}
      >
        <div>
          <div className="disclosureBody">{children}</div>
        </div>
      </div>
    </div>
  );
}
