import { day, type Case, type Status } from "./api";

export const isShop = (c: Case) => c.kind === "shopping_refund";
export const title = (c: Case) => c.party ?? (isShop(c) ? "Online shop" : "UPI payment");
export const NEEDS_YOU: Status[] = ["needs_info", "no_date", "overdue", "escalate", "compensation"];
export const needsYou = (c: Case) => NEEDS_YOU.includes(c.status);
export const late = (c: Case) => `${c.days_late} day${c.days_late === 1 ? "" : "s"} late`;

/** The colour a payment wears everywhere: red needs you, blue is waiting, yellow is a question, green is back. */
export type Look = "red" | "blue" | "yellow" | "green";
export const look = (c: Case): Look => c.status === "needs_info" ? "yellow" : c.status === "closed" ? "green" : needsYou(c) ? "red" : "blue";

/** What is still to come: the money and any delay amount, or only the delay amount once the money is back. */
export const stillOwed = (c: Case) => c.status === "closed" ? 0 : (c.refunded_on ? 0 : c.amount_paise) + c.compensation_paise;

export const short = (iso: string) => day(iso).replace(/ \d{4}$/, "");

const daysTo = (from: string, to: string) => Math.round((Date.parse(to) - Date.parse(from)) / 864e5);
export const daysLeft = (c: Case, today: string) => (c.due ? Math.max(0, daysTo(today, c.due)) : 0);
export const passed = (c: Case, today: string) => (c.due ? Math.min(1, Math.max(0.03, daysTo(c.event_date, today) / Math.max(1, daysTo(c.event_date, c.due)))) : 0);

export function label(c: Case, today: string): string {
  switch (c.status) {
    case "needs_info": return "One answer needed";
    case "no_date": return "No date given";
    case "waiting": { const n = daysLeft(c, today); return n === 0 ? "Due today" : `${n} day${n === 1 ? "" : "s"} left`; }
    case "overdue": return late(c);
    case "complained": return "Complaint sent";
    case "escalate": return `Complained ${short(c.complained_on!)}`;
    case "escalated": return "Escalated";
    case "compensation": return "Extra still due?";
    case "closed": return `Back ${short(c.refunded_on!)}`;
  }
}

/** The sentence that leads into the big number. */
export function lead(c: Case): string {
  const who = title(c), shop = isShop(c), who2 = c.party ? ` to ${c.party}` : "";
  switch (c.status) {
    case "needs_info": return "I need one answer about this payment";
    case "no_date": return `${who} owes you a refund`;
    case "waiting": return shop ? `${who} has until ${short(c.due!)} to pay you` : `This payment${who2} failed. It should be back by ${short(c.due!)}`;
    case "overdue": return shop ? `${who} promised this by ${short(c.due!)}` : `${c.amount}${who2} never arrived. Your bank may owe you`;
    case "complained": return shop ? `${who} has your complaint. You're owed` : "Your bank has your complaint. You may be owed";
    case "escalate": return "Your complaint is a month old. You may be owed";
    case "escalated": return `The ${c.higher.title} has your complaint. You may be owed`;
    case "compensation": return `Your ${c.amount} came back ${late(c)}. Your bank may still owe you`;
    case "closed": return `This came back on ${short(c.refunded_on!)}`;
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
