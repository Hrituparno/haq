import type { Step } from "@/lib/api";

const names: Record<string, string> = {
  check_safety: "Checked for scams", read_message: "Read the message", read_again: "Read it a second time",
  check_facts: "Checked facts against the message", ask_user: "Asked you", find_rule: "Found the rule",
  calculate_deadline: "Worked out the deadline", match_open_case: "Looked through open cases", open_case: "Opened a case",
  dismiss: "Stopped", guard: "Guard stepped in", entered_by_hand: "Took your details",
};

export function Steps({ steps }: { steps: Step[] }) {
  return <ol className="steps">{steps.map((s, i) => <li key={i} className={s.ok ? "" : "flag"}><b>{names[s.tool] ?? s.tool}</b><br />{s.summary}</li>)}</ol>;
}
