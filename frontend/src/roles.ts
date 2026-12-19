import {
  Network,
  Search,
  Terminal,
  ScanEye,
  ShieldCheck,
  FileText,
} from "lucide-react";
export const roles = [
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

export const profiles = {
  Manager: [
    "Mission orchestration",
    ["Planning", "Delegation", "Scheduling"],
    "Coordinates mission execution",
  ],
  Researcher: [
    "Document research",
    ["Extraction", "Source review", "Citation"],
    "Connects findings to supplied sources",
  ],
  Executor: [
    "Task execution",
    ["Data processing", "Calculation", "Visualization"],
    "Runs approved operations on mission data",
  ],
  Critic: [
    "Quality review",
    ["Review", "Gap detection", "Feedback"],
    "Flags errors and unmet requirements",
  ],
  Verifier: [
    "Evidence validation",
    ["Verification", "Cross-checking", "Validation"],
    "Checks whether evidence supports the results",
  ],
  Reporter: [
    "Report preparation",
    ["Synthesis", "Formatting", "Delivery"],
    "Organizes findings and references for delivery",
  ],
} as const;
