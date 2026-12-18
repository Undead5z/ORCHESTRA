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
