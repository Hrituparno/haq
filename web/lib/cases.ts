import { day, money, type Case, type Status } from "./api";

export const isShop = (c: Case) => c.kind === "shopping_refund";
export const title = (c: Case) => c.party ?? ({ shopping_refund: "Online shop", atm_cash: "ATM cash", imps_transfer: "IMPS transfer", wallet_payment: "Wallet payment" }[c.kind] ?? "UPI payment");
export const NEEDS_YOU: Status[] = ["needs_info", "no_date", "overdue", "escalate", "compensation"];
export const needsYou = (c: Case) => NEEDS_YOU.includes(c.status);
export const late = (c: Case) => `${c.days_late} day${c.days_late === 1 ? "" : "s"} late`;

/** The colour a payment wears everywhere: red needs you, blue is waiting, yellow is a question, green is back. */
export type Look = "red" | "blue" | "yellow" | "green";
/** Waiting on the bank about the extra ₹100 a day. */
const claimWaits = (c: Case) => c.status === "compensation" && !!c.asked_on && !c.letter;
export const look = (c: Case): Look => c.status === "needs_info" || c.unconfirmed ? "yellow" : claimWaits(c) ? "blue" : c.status === "closed" ? "green" : needsYou(c) ? "red" : "blue";

/** What is still to come: the money and any delay amount, or only the delay amount once the money is back. */
export const stillOwed = (c: Case) => c.status === "closed" ? 0 : c.left_paise + c.compensation_paise;
/** Who has to pay: the shop, the wallet company or the bank. */
export const payer = (c: Case) => isShop(c) ? title(c) : c.kind === "wallet_payment" ? "Your wallet company" : "Your bank";

export const short = (iso: string) => day(iso).replace(/ \d{4}$/, "");

const daysTo = (from: string, to: string) => Math.round((Date.parse(to) - Date.parse(from)) / 864e5);
export const daysLeft = (c: Case, today: string) => (c.due ? Math.max(0, daysTo(today, c.due)) : 0);
export const passed = (c: Case, today: string) => (c.due ? Math.min(1, Math.max(0.03, daysTo(c.event_date, today) / Math.max(1, daysTo(c.event_date, c.due)))) : 0);

export function label(c: Case, today: string): string {
  if (c.unconfirmed && c.status !== "needs_info") return "Check the details";
  switch (c.status) {
    case "needs_info": return "One answer needed";
    case "no_date": return "No date given";
    case "waiting": { const n = daysLeft(c, today); return n === 0 ? "Due today" : `${n} day${n === 1 ? "" : "s"} left`; }
    case "overdue": return late(c);
    case "complained": return "Complaint sent";
    case "escalate": return c.refused_on ? "They refused" : `Complained ${short(c.complained_on!)}`;
    case "escalated": return "Escalated";
    case "compensation": return c.ask_raised_on ? "Claim escalated" : !c.asked_on ? "Extra still due?" : c.letter ? "Take it higher" : "Asked for extra";
    case "closed": return c.reached_on ? "Reached them" : `Back ${short(c.refunded_on!)}`;
  }
}

/** The sentence that leads into the big number. */
export function lead(c: Case): string {
  const who = title(c), shop = isShop(c), who2 = c.party ? ` to ${c.party}` : "", part = shop && c.back_paise > 0;
  switch (c.status) {
    case "needs_info": return "I need one answer about this payment";
    case "no_date": return c.reason === "store_credit" ? `${who} gave store credit instead of your money` : c.reason === "rejected" ? `${who} rejected your refund` : part ? `${who} still owes you` : `${who} owes you a refund`;
    case "waiting": return shop ? `${who} has until ${c.due_about ? "about " : ""}${short(c.due!)} to pay you${part ? " the rest" : ""}` : c.kind === "atm_cash" ? `The ATM gave no cash. This should be back by ${short(c.due!)}` : `This payment${who2} failed. It should be back by ${short(c.due!)}`;
    case "overdue": return shop ? (part ? `${who} sent part of it and still owes you` : `${who} promised this by ${c.due_about ? "about " : ""}${short(c.due!)}`)
      : c.kind === "atm_cash" ? `The ATM took ${c.amount} and gave no cash. Your bank may owe you` : `${c.amount}${who2} never arrived. ${payer(c)} may owe you`;
    case "complained": return shop ? `${who} has your complaint. You're owed` : `${payer(c)} has your complaint. You may be owed`;
    case "escalate": return c.refused_on ? `${payer(c)} refused your complaint. You may still be owed` : "Your complaint is a month old. You may be owed";
    case "escalated": return `The ${c.higher.title} has your complaint. You may be owed`;
    case "compensation": return `Your ${c.amount} came back ${late(c)}. ${payer(c)} may still owe you`;
    case "closed": return c.reached_on ? `This reached ${c.party ?? "the other person"} on ${short(c.reached_on)}` : `This came back on ${short(c.refunded_on!)}`;
  }
}

export type Stage = { name: string; note?: string; state: "done" | "now" | "next" };

/** The path a case follows, for the progress line. */
export function stages(c: Case): Stage[] {
  const back = !!c.refunded_on || !!c.reached_on;
  const s: Stage[] = [{ name: isShop(c) ? "Refund started" : c.kind === "wallet_payment" ? "Money left your wallet" : "Money left your account", note: day(c.event_date), state: "done" }];
  const passed = c.days_late > 0 || !!c.complained_on;
  if (c.status === "needs_info") s.push({ name: "One question for you", state: "now" });
  else if (c.due) s.push({ name: `Due back by ${c.due_about ? "about " : ""}${day(c.due)}`, note: passed ? (back || c.days_late ? late(c) : undefined) : undefined, state: back || passed ? "done" : "now" });
  if (c.complained_on) s.push({ name: "Complaint sent", note: day(c.complained_on), state: back || c.status !== "complained" ? "done" : "now" });
  else if (!back) s.push({ name: "Send a complaint", note: c.status === "waiting" ? "Only if it's late" : undefined, state: c.status === "overdue" || c.status === "no_date" ? "now" : "next" });
  if (c.refused_on) s.push({ name: "They refused", note: day(c.refused_on), state: "done" });
  if (isShop(c) && c.back_paise > 0 && !back) s.push({ name: `${money(c.back_paise)} came back`, note: `${money(c.left_paise)} still due`, state: "done" });
  if (c.status === "escalate" || c.status === "escalated") s.push({ name: c.higher.title, state: "now" });
  else if (c.complained_on && !back) s.push({ name: c.higher.title, note: `From ${day(c.can_escalate_from!)}`, state: "next" });
  s.push({ name: c.reached_on ? "Reached the other person" : "Money back", note: back ? day((c.refunded_on ?? c.reached_on)!) : undefined, state: back ? "done" : "next" });
  if (c.asked_on) s.push({ name: "Asked for the extra", note: day(c.asked_on), state: "done" });
  if (c.status === "compensation") s.push({ name: c.ask_raised_on ? "RBI Ombudsman" : "Compensation", note: `${c.compensation} may be due`, state: "now" });
  return s;
}
