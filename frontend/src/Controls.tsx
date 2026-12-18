import * as Select from "@radix-ui/react-select";
import { Check, ChevronDown, Search, X } from "lucide-react";
import { useRef } from "react";

type Field = { label: string; value: string; change: (value: string) => void };
export function SearchField({ label, value, change }: Field) {
  const input = useRef<HTMLInputElement>(null);
  return (
    <div className="searchField">
      <Search aria-hidden />
      <input
        ref={input}
        type="search"
        aria-label={label}
        placeholder={label}
        value={value}
        onChange={(e) => change(e.target.value)}
      />
      {value && (
        <button
          type="button"
          aria-label={"Clear " + label.toLowerCase()}
          onClick={() => {
            change("");
            input.current?.focus();
          }}
        >
          <X />
        </button>
      )}
    </div>
  );
}
export function Choice({
  label,
  value,
  change,
  options,
}: Field & { options: [string, string][] }) {
  return (
    <Select.Root
      value={value || "__all"}
      onValueChange={(v) => change(v === "__all" ? "" : v)}
    >
      <Select.Trigger aria-label={label} className="choice">
        <Select.Value />
        <Select.Icon asChild>
          <ChevronDown />
        </Select.Icon>
      </Select.Trigger>
      <Select.Portal>
        <Select.Content
          position="popper"
          sideOffset={6}
          collisionPadding={10}
          className="choices"
        >
          <Select.Viewport>
            {options.map(([v, name]) => (
              <Select.Item key={v} value={v || "__all"} className="option">
                <Select.ItemText>{name}</Select.ItemText>
                <Select.ItemIndicator>
                  <Check />
                </Select.ItemIndicator>
              </Select.Item>
            ))}
          </Select.Viewport>
        </Select.Content>
      </Select.Portal>
    </Select.Root>
  );
}
