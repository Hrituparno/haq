import { day, type Case, type Status } from "./api";

export const isShop = (c: Case) => c.kind === "shopping_refund";
export const title = (c: Case) => c.party ?? (isShop(c) ? "Online shop" : "UPI payment");
export const NEEDS_YOU: Status[] = ["needs_info", "no_date", "overdue", "escalate", "compensation"];
export const needsYou = (c: Case) => NEEDS_YOU.includes(c.status);
export const late = (c: Case) => `${c.days_late} day${c.days_late === 1 ? "" : "s"} late`;
export const tone = (c: Case) => (c.status === "closed" ? "good" : needsYou(c) ? "act" : "wait");
const short = (iso: string) => day(iso).replace(/ \d{4}$/, "");

export function label(c: Case): string {
  switch (c.status) {
    case "needs_info": return "Answer needed";
    case "no_date": return "No date given";
    case "waiting": return `Due ${short(c.due!)}`;
    case "overdue": return late(c);
    case "complained": return "Complaint sent";
    case "escalate": return "Take it higher";
    case "escalated": return "Escalated";
    case "compensation": return `${c.compensation} more due?`;
    case "closed": return "Money back";
  }
}

export type Stage = { name: string; note?: string; state: "done" | "now" | "next" };

/** The path a case follows, for the progress line. */
export function stages(c: Case): Stage[] {
  const back = !!c.refunded_on;
  const s: Stage[] = [{ name: isShop(c) ? "Refund started" : "Money left your account", note: day(c.event_date), state: "done" }];
  const passed = c.days_late > 0 || !!c.complained_on;
  if (c.status === "needs_info") s.push({ name: "One question for you", state: "now" });
  else if (c.due) s.push({ name: `Due back by ${day(c.due)}`, note: passed ? (back || c.days_late ? late(c) : undefined) : undefined, state: back || passed ? "done" : "now" });
  if (c.complained_on) s.push({ name: "Complaint sent", note: day(c.complained_on), state: back || c.status !== "complained" ? "done" : "now" });
  else if (!back) s.push({ name: "Send a complaint", note: c.status === "waiting" ? "Only if it's late" : undefined, state: c.status === "overdue" || c.status === "no_date" ? "now" : "next" });
  if (c.status === "escalate" || c.status === "escalated") s.push({ name: c.higher.title, state: "now" });
  else if (c.complained_on && !back) s.push({ name: c.higher.title, note: `From ${day(c.can_escalate_from!)}`, state: "next" });
  s.push({ name: "Money back", note: back ? day(c.refunded_on!) : undefined, state: back ? "done" : "next" });
  if (c.status === "compensation") s.push({ name: "Compensation", note: `${c.compensation} may be due`, state: "now" });
  return s;
}
