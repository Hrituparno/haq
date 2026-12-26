"use client";
import { useEffect, useState } from "react";
import { api, day, type Case } from "@/lib/api";
import { isShop, label, late, stages, title, tone } from "@/lib/cases";
import { Icon } from "./Icon";
import { Avatar } from "./Row";
import { Manual } from "./Manual";
import { Sheet } from "./Sheet";
import { Steps } from "./Steps";

type Act = (work: () => Promise<unknown>) => () => Promise<boolean>;

export function CaseView({ c, today, onChange }: { c: Case; today: string; onChange: () => Promise<void> }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [sheet, setSheet] = useState<"" | "letter" | "returned" | "delete" | "fix">("");
  const act: Act = (work) => async () => {
    setBusy(true); setError("");
    try { await work(); await onChange(); return true; } catch (e) { setError((e as Error).message); return false; } finally { setBusy(false); }
  };
  const canReturn = !c.refunded_on && c.status !== "needs_info";
  const extra = c.compensation_paise > 0;

  return (
    <article className="case">
      <a className="round back" href="#cases" aria-label="Back to cases"><Icon name="back" /></a>
      <header className="case-top">
        <Avatar c={c} big />
        <h1>{title(c)}</h1>
        <p className="amount">{c.amount ?? "₹ ?"}</p>
        <p className={`pill ${tone(c)}`}>{label(c)}</p>
        {c.sample && <p className="hint">Demo case</p>}
      </header>

      <section className="next" aria-label="Next step">
        {c.status === "needs_info" ? <Question key={c.question} c={c} act={act} busy={busy} /> : <p>{advice(c)}</p>}
        {extra && c.status !== "closed" && <p className="extra"><b>+ {c.compensation}</b> possible compensation for the delay</p>}
        {c.date_assumed && !c.refunded_on && <p className="hint">The message had no date, so I used the day you received it.</p>}
        {error && !sheet && <p className="error" role="alert">{error}</p>}
        {c.letter && <button type="button" className="main wide" onClick={() => setSheet("letter")}>{c.status === "compensation" ? "Ask for compensation" : c.status === "escalate" ? `Write to the ${c.higher.title}` : "Review complaint"}</button>}
        {c.status === "waiting" && <button type="button" className="main wide" disabled={busy} onClick={act(async () => {
          const url = URL.createObjectURL(await api.reminder(c.id));
          const a = document.createElement("a"); a.href = url; a.download = "haq-reminder.ics"; a.click();
          setTimeout(() => URL.revokeObjectURL(url), 5000);
        })}><Icon name="bell" size={20} /> Remind me in my calendar</button>}
        {c.status === "compensation" && <button type="button" className="wide" disabled={busy} onClick={act(() => api.mark(c.id, "compensated"))}>I got the compensation</button>}
        {canReturn && <button type="button" className="wide" onClick={() => setSheet("returned")}>Money came back</button>}
      </section>

      <section className="block"><h2>Progress</h2>
        <ol className="stages">{stages(c).map((s) => <li key={s.name} className={s.state}>
          <span className="dot">{s.state === "done" && <Icon name="check" size={16} />}</span><b>{s.name}</b>{s.note && <span>{s.note}</span>}
          <span className="sr">{{ done: "Done", now: "Current step", next: "Not reached yet" }[s.state]}</span></li>)}</ol>
      </section>

      <section className="block">
        <button type="button" className="wide" onClick={() => setSheet("fix")}><Icon name="pen" size={18} /> Fix details</button>
        {c.reference && <p className="fact"><span>{isShop(c) ? "Order number" : "UPI reference"}</span><b>{c.reference}</b></p>}
        {c.rule && <details><summary>The rule behind this</summary><p>{c.rule.plain}</p><p><a href={c.rule.url} target="_blank" rel="noreferrer">{c.rule.source}</a></p></details>}
        <details><summary>What the agent did</summary><Steps steps={c.trace} /></details>
        <details><summary>History</summary><ul className="history">{c.events.map((e, i) => <li key={i}><time>{day(e.on)}</time> {e.text}</li>)}</ul></details>
        <details><summary>Original message</summary><blockquote>{c.message}</blockquote></details>
        <button type="button" className="link danger" onClick={() => setSheet("delete")}>Delete case</button>
      </section>

      {sheet === "letter" && c.letter && <Sheet title="Your complaint" onClose={() => setSheet("")}>
        <Letter c={c} error={error} busy={busy} sent={c.status === "compensation" ? null : async () => {
          if (await act(() => api.mark(c.id, c.status === "escalate" ? "escalated" : "complained"))()) setSheet("");
        }} /></Sheet>}
      {sheet === "returned" && <Sheet title="Money came back" onClose={() => setSheet("")}>
        <Returned c={c} today={today} error={error} busy={busy} save={async (on) => { if (await act(() => api.mark(c.id, "refunded", on))()) setSheet(""); }} /></Sheet>}
      {sheet === "fix" && <Sheet title="Fix the details" onClose={() => setSheet("")}><Manual today={today} c={c} onAdded={async () => { await onChange(); setSheet(""); }} /></Sheet>}
      {sheet === "delete" && <Sheet title="Delete this case?" onClose={() => setSheet("")}>
        <p>This removes the message and its history. It can&apos;t be undone.</p>
        {error && <p className="error" role="alert">{error}</p>}
        <button type="button" className="main bad wide" disabled={busy} onClick={async () => { if (await act(() => api.remove(c.id))()) location.hash = "cases"; }}>Delete case</button>
        <button type="button" className="wide" onClick={() => setSheet("")}>Keep it</button></Sheet>}
    </article>
  );
}

function advice(c: Case): string {
  switch (c.status) {
    case "waiting": return `Nothing to do yet. If it isn't back after ${day(c.due!)}, your complaint will be ready here.`;
    case "no_date": return "The shop gave no date, so ask its grievance officer for one. It has one month to settle your complaint.";
    case "overdue": return isShop(c) ? `The shop said you'd have it by ${day(c.due!)}. Your complaint is ready.` : `The bank had to return this by ${day(c.due!)}. Your complaint is ready.`;
    case "complained": return `If this isn't settled, you can go to the ${c.higher.title} from ${day(c.can_escalate_from!)}.`;
    case "escalate": return `A month has passed since your complaint. You can now go to the ${c.higher.title}, for free.${c.escalate_by ? ` File by ${day(c.escalate_by)} to be safe.` : ""}`;
    case "escalated": return `You took this to the ${c.higher.title}. Tell me when the money arrives.`;
    case "compensation": return `Your money came back ${late(c)}. Check your statement: the bank should have added compensation.`;
    default: return c.days_late ? "All settled." : "All settled. The money came back on time.";
  }
}

function Question({ c, act, busy }: { c: Case; act: Act; busy: boolean }) {
  const [v, setV] = useState("");
  const say = (x: string) => act(() => api.answer(c.id, x));
  if (c.question === "payee") return <>
    <p><b>Who were you paying?</b> A failed payment to a person is due back in 1 day, and to a shop in 5 days.</p>
    <div className="pick">
      <button type="button" disabled={busy} onClick={say("person")}><Icon name="person" /> A person</button>
      <button type="button" disabled={busy} onClick={say("shop")}><Icon name="shop" /> A shop</button>
    </div></>;
  const amount = c.question === "amount";
  return <form onSubmit={(e) => { e.preventDefault(); say(v)(); }}>
    <label>{amount ? "How much was it, in rupees?" : "What date did the shop promise the refund by?"}
      <input type={amount ? "text" : "date"} inputMode={amount ? "decimal" : undefined} value={v} onChange={(e) => setV(e.target.value)} required /></label>
    <button className="main wide" disabled={busy}>Save</button>
    {!amount && <button type="button" className="wide" disabled={busy} onClick={say("none")}>It gave no date</button>}
  </form>;
}

function Letter({ c, sent, busy, error }: { c: Case; sent: (() => void) | null; busy: boolean; error: string }) {
  const l = c.letter!;
  const [body, setBody] = useState(l.body);
  const [copied, setCopied] = useState("");
  return <>
    <p><b>To</b> {l.to}<br /><b>Subject</b> {l.subject}</p>
    <label>Check this and fill in the parts in [brackets]
      <textarea rows={11} value={body} onChange={(e) => setBody(e.target.value)} /></label>
    <div className="pick">
      <button type="button" onClick={async () => { try { await navigator.clipboard.writeText(body); setCopied("Copied"); } catch { setCopied("Couldn't copy. Select the text instead."); } }}>Copy</button>
      <a className="button" href={`mailto:?subject=${encodeURIComponent(l.subject)}&body=${encodeURIComponent(body)}`}>Open in email</a>
    </div>
    <p role="status" className="hint">{copied || "Haq never sends anything. You do, after checking it."}</p>
    {error && <p className="error" role="alert">{error}</p>}
    {sent && <button type="button" className="main wide" disabled={busy} onClick={sent}>I sent this</button>}
  </>;
}

function Returned({ c, today, save, busy, error }: { c: Case; today: string; save: (on: string) => void; busy: boolean; error: string }) {
  const [on, setOn] = useState(today);
  useEffect(() => setOn(today), [today]);
  return <form onSubmit={(e) => { e.preventDefault(); save(on); }}>
    <label>Which day did it arrive?<input type="date" value={on} min={c.event_date} max={today} onChange={(e) => setOn(e.target.value)} required /></label>
    <p className="hint">The day matters. If it came late, you may be owed more.</p>
    {error && <p className="error" role="alert">{error}</p>}
    <button className="main wide" disabled={busy}>Save</button>
  </form>;
}
