export type Rule = { title: string; plain: string; source: string; url: string };
export type Step = { tool: string; summary: string; ok: boolean };
export type Status = "needs_info" | "no_date" | "waiting" | "overdue" | "complained" | "escalate" | "escalated" | "compensation" | "closed";
export type Case = {
  id: string; kind: string; status: Status; party: string | null; reference: string | null;
  amount: string | null; amount_paise: number; event_date: string; date_assumed: boolean; due: string | null;
  days_late: number; compensation: string; compensation_paise: number; question: "payee" | "amount" | "promise" | null;
  complained_on: string | null; refunded_on: string | null; can_escalate_from: string | null; escalate_by: string | null; sample: boolean;
  left_paise: number; back_paise: number; refused_on: string | null; reached_on: string | null;
  reason: "store_credit" | "rejected" | null; undo: string | null; due_about: boolean;
  unconfirmed: boolean; asked_on: string | null; ask_refused_on: string | null; ask_raised_on: string | null; claim_from: string | null; dropped_on: string | null;
  rule: Rule | null; higher: Rule; letter: { to: string; subject: string; body: string } | null;
  message: string; trace: Step[]; events: { on: string; text: string }[];
};
export type Book = { today: string; days_ahead: number; cases: Case[] };
export type Ask = "trouble" | "debited" | "whose" | "store_credit" | "rejected" | "paid_on" | "twice" | "which" | "same";
export type Answers = Partial<Record<Exclude<Ask, "which">, string>> & { which?: number[] };
export type Advice = { title: string; steps: string[]; urgent: boolean; form: boolean; forward: string | null; source: string | null; url: string | null };
export type Option = { amount: string; party: string | null; date: string | null };
export type Outcome = {
  outcome: "scam" | "not_a_claim" | "help" | "ask" | "several" | "needs_info" | "case" | "money_back"; trace: Step[]; reasons: string[];
  injection: boolean; case: Case | null; match: Case | null; duplicate: boolean; arrived_on: string | null;
  partial: boolean; arrived: string | null; arrived_paise: number | null; advice: Advice | null; ask: Ask | null; options: (Option | string)[]; cases: Case[];
};
export type Doc = { text: string; kind: "pdf" | "image" | "email" | "word" | "text"; scanned: boolean; trimmed: boolean; doubtful: string[]; received_on: string | null };
export type Insights = {
  months: number; cases: number; has_sample: boolean; back: number; out: number; back_count: number; out_count: number;
  days_to_return: number | null; on_time: number; on_time_of: number; compensation_possible: number; compensation_received: number;
  by_month: { month: string; back: number; out: number }[]; stages: { key: string; name: string; cases: number; amount: number }[];
  waits: { name: string; cases: number; late: number; open: number }[]; notes: string[];
  agent: { messages: number; outcomes: { key: string; name: string; count: number }[]; dropped: number; blocked: number; millis: number | null; readers: string[] };
};
type Checks = Record<string, { hit: number; of: number }>;
export type Accuracy = { readers: { reader: string; heldout: { messages: number; checks: Checks } }[] };

let memoryKey = "";
function key(): string {
  if (memoryKey) return memoryKey;
  try { memoryKey = localStorage.getItem("haq-key") ?? ""; } catch { /* storage blocked: key lasts for this visit */ }
  if (!memoryKey) {
    memoryKey = Array.from(crypto.getRandomValues(new Uint8Array(24)), (b) => b.toString(16).padStart(2, "0")).join("");
    try { localStorage.setItem("haq-key", memoryKey); } catch { /* as above */ }
  }
  return memoryKey;
}

async function call(path: string, method = "GET", body?: unknown): Promise<Response> {
  const form = body instanceof FormData;
  let r: Response;
  try {
    r = await fetch(`/api${path}`, {
      method,
      headers: { "X-Workspace": key(), ...(body && !form ? { "Content-Type": "application/json" } : {}) },
      body: form ? body : body ? JSON.stringify(body) : undefined,
    });
  } catch {
    throw new Error("Can't reach Haq. Check your connection and try again.");
  }
  if (!r.ok) {
    const detail = await r.json().then((d) => d.detail).catch(() => null);
    throw new Error(typeof detail === "string" ? detail : r.status === 422 ? "Something in that entry isn't valid. Check it and try again." : "Haq hit a problem. Try again in a minute.");
  }
  return r;
}
const json = <T,>(path: string, method?: string, body?: unknown) => call(path, method, body).then((r) => r.json() as Promise<T>);

export const api = {
  book: () => json<Book>("/cases"),
  send: (text: string, received_on?: string, example = false, answers: Answers = {}) => json<Outcome>("/messages", "POST", { text, received_on: received_on || null, example, answers }),
  confirm: (id: string) => json<Case>(`/cases/${id}/confirm`, "POST"),
  undo: (id: string) => json<Case>(`/cases/${id}/undo`, "POST"),
  clean: (text: string) => json<{ text: string }>("/reports/clean", "POST", { text }),
  report: (text: string, outcome: string, problem: string) => call("/reports", "POST", { text, outcome, problem }),
  document: (file: File) => { const f = new FormData(); f.append("file", file); return json<Doc>("/documents", "POST", f); },
  manual: (body: object) => json<Case>("/cases", "POST", body),
  correct: (id: string, body: object) => json<Case>(`/cases/${id}`, "PUT", body),
  answer: (id: string, value: string) => json<Case>(`/cases/${id}/answer`, "POST", { value }),
  mark: (id: string, what: string, on?: string, amount_rupees?: number) => json<Case>(`/cases/${id}/mark`, "POST", { what, on: on || null, amount_rupees: amount_rupees ?? null }),
  remove: (id: string) => call(`/cases/${id}`, "DELETE"),
  clock: (days: number) => json<Book>("/clock", "POST", { days }),
  wipe: () => call("/workspace", "DELETE"),
  reminder: (id: string) => call(`/cases/${id}/reminder.ics`).then((r) => r.blob()),
  insights: (months: number) => json<Insights>(`/insights?months=${months}`),
  addSample: () => call("/sample", "POST"),
  removeSample: () => call("/sample", "DELETE"),
  accuracy: () => json<Accuracy>("/accuracy"),
};

export const day = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short", year: "numeric" });
export const money = (paise: number) =>
  "₹" + (paise / 100).toLocaleString("en-IN", { minimumFractionDigits: paise % 100 ? 2 : 0, maximumFractionDigits: 2 });
