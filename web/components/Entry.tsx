"use client";
import { useEffect, useState } from "react";
import { api, day, type Case } from "@/lib/api";
import { Steps } from "./Steps";

const isShop = (c: Case) => c.kind === "shopping_refund";
const late = (c: Case) => `${c.days_late} day${c.days_late === 1 ? "" : "s"} late`;

function headline(c: Case): string {
  switch (c.status) {
    case "needs_info": return "Needs one answer from you";
    case "no_date": return "No refund date given";
    case "waiting": return `Due by ${day(c.due!)}`;
    case "overdue": return late(c);
    case "complained": return `Complaint sent ${day(c.complained_on!)}`;
    case "escalate": return "Ready to take higher";
    case "escalated": return `With the ${c.higher.title}`;
    case "compensation": return `Back ${late(c)}`;
    case "closed": return c.refunded_on ? `Back on ${day(c.refunded_on)}` : "Closed";
  }
}

export function Entry({ c, today, open, toggle, onChange }: { c: Case; today: string; open: boolean; toggle: () => void; onChange: () => Promise<void> }) {
  return (
    <li className={`entry ${c.status}`} id={`case-${c.id}`}>
      <button type="button" className="row" aria-expanded={open} onClick={toggle}>
        <span className="who"><b>{c.party ?? (isShop(c) ? "Online shop" : "UPI payment")}</b>
          <span>{isShop(c) ? "Shopping refund" : "Failed UPI payment"}, {day(c.event_date)}</span></span>
        <span className="sum"><b>{c.amount ?? "Amount?"}</b><span className="state">{headline(c)}</span></span>
      </button>
      {open && <Detail c={c} today={today} onChange={onChange} />}
    </li>
  );
}

function Detail({ c, today, onChange }: { c: Case; today: string; onChange: () => Promise<void> }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [cameOn, setCameOn] = useState(today);
  const [sure, setSure] = useState(false);
  useEffect(() => setCameOn(today), [today]);
  const act = (work: () => Promise<unknown>) => async () => {
    setBusy(true); setError("");
    try { await work(); await onChange(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };
  const higher = c.status === "escalate";
  const canReturn = !c.refunded_on && c.status !== "needs_info";

  return (
    <div className="detail">
      {c.status === "needs_info" && <Question key={c.question} c={c} act={act} busy={busy} />}
      {c.status === "waiting" && <p>There is nothing to do yet. If the money isn&apos;t back after {day(c.due!)}, a complaint will be ready here.</p>}
      {c.status === "no_date" && <p>The shop set no date, so ask its grievance officer for one. It has one month to settle your complaint.</p>}
      {c.status === "overdue" && (c.compensation_paise > 0
        ? <p>The money should have been back by {day(c.due!)}. You may also be owed <strong>{c.compensation}</strong> for the delay so far.</p>
        : <p>The shop said you would have the money by {day(c.due!)}. Send the complaint below.</p>)}
      {c.status === "complained" && <p>If this isn&apos;t settled, you can take it to the {c.higher.title} from {day(c.can_escalate_from!)}.
        {c.compensation_paise > 0 && <> Possible compensation so far: <strong>{c.compensation}</strong>.</>}</p>}
      {c.status === "escalate" && <p>A month has passed since your complaint. {c.higher.plain}</p>}
      {c.status === "escalated" && <p>You took this to the {c.higher.title}. Tell me when the money arrives.</p>}
      {c.status === "compensation" && <p>Your {c.amount} came back {late(c)}, so the bank may owe you <strong>{c.compensation}</strong> more. Check your statement. If it isn&apos;t there, send this.</p>}
      {c.status === "closed" && <p>All settled.{c.refunded_on && c.days_late === 0 ? " The money came back on time." : ""}</p>}
      {c.date_assumed && !c.refunded_on && <p className="hint">The message had no date, so I used the day you received it.</p>}

      {c.letter && <Letter key={c.letter.body} c={c} />}
      {error && <p className="error" role="alert">{error}</p>}

      <div className="actions">
        {(c.status === "overdue" || c.status === "no_date") && <button type="button" className="main" disabled={busy} onClick={act(() => api.mark(c.id, "complained"))}>I sent this complaint</button>}
        {higher && <button type="button" className="main" disabled={busy} onClick={act(() => api.mark(c.id, "escalated"))}>I sent this to the {c.higher.title}</button>}
        {c.status === "compensation" && <button type="button" className="main" disabled={busy} onClick={act(() => api.mark(c.id, "compensated"))}>I got the compensation</button>}
        {c.status === "waiting" && <button type="button" disabled={busy} onClick={act(async () => {
          const url = URL.createObjectURL(await api.reminder(c.id));
          const a = document.createElement("a"); a.href = url; a.download = "haq-reminder.ics"; a.click();
          setTimeout(() => URL.revokeObjectURL(url), 5000);
        })}>Add reminder to calendar</button>}
      </div>
      {canReturn && <div className="returned">
        <label className="inline">Money came back on <input type="date" value={cameOn} min={c.event_date} max={today} onChange={(e) => setCameOn(e.target.value)} /></label>
        <button type="button" disabled={busy || !cameOn} onClick={act(() => api.mark(c.id, "refunded", cameOn))}>Mark as returned</button>
      </div>}

      {c.rule && <details><summary>The rule behind this</summary><p>{c.rule.plain}</p><p><a href={c.rule.url} target="_blank" rel="noreferrer">{c.rule.source}</a></p></details>}
      <details><summary>What the agent did</summary><Steps steps={c.trace} /></details>
      <details><summary>History and original message</summary>
        <ul className="history">{c.events.map((e, i) => <li key={i}><time>{day(e.on)}</time> {e.text}</li>)}</ul>
        <blockquote>{c.message}</blockquote>
      </details>
      {sure
        ? <p className="actions"><button type="button" disabled={busy} onClick={act(() => api.remove(c.id))}>Delete this case</button><button type="button" className="link" onClick={() => setSure(false)}>Keep it</button></p>
        : <button type="button" className="link" onClick={() => setSure(true)}>Delete case</button>}
    </div>
  );
}

function Question({ c, act, busy }: { c: Case; act: (w: () => Promise<unknown>) => () => Promise<void>; busy: boolean }) {
  const [v, setV] = useState("");
  const say = (x: string) => act(() => api.answer(c.id, x));
  if (c.question === "payee") return <>
    <p><strong>Who were you paying?</strong> The bank has 1 day to return a failed payment to a person and 5 days for a shop.</p>
    <div className="actions"><button type="button" disabled={busy} onClick={say("person")}>A person</button><button type="button" disabled={busy} onClick={say("shop")}>A shop or business</button></div>
  </>;
  const amount = c.question === "amount";
  return (
    <form onSubmit={(e) => { e.preventDefault(); say(v)(); }}>
      <label><strong>{amount ? "How much was it, in rupees?" : "What date did the shop promise the refund by?"}</strong>
        <input type={amount ? "text" : "date"} inputMode={amount ? "decimal" : undefined} value={v} onChange={(e) => setV(e.target.value)} required /></label>
      <div className="actions"><button className="main" disabled={busy}>Save</button>
        {!amount && <button type="button" disabled={busy} onClick={say("none")}>It gave no date</button>}</div>
    </form>
  );
}

function Letter({ c }: { c: Case }) {
  const l = c.letter!;
  const [body, setBody] = useState(l.body);
  const [copied, setCopied] = useState("");
  return (
    <div className="letter">
      <p><b>To</b> {l.to}<br /><b>Subject</b> {l.subject}</p>
      <label htmlFor={`letter-${c.id}`}>Check this and fill in the parts in [brackets]</label>
      <textarea id={`letter-${c.id}`} rows={14} value={body} onChange={(e) => setBody(e.target.value)} />
      <div className="actions">
        <button type="button" onClick={async () => {
          try { await navigator.clipboard.writeText(body); setCopied("Copied"); } catch { setCopied("Couldn't copy. Select the text instead."); }
        }}>Copy letter</button>
        <a className="button" href={`mailto:?subject=${encodeURIComponent(l.subject)}&body=${encodeURIComponent(body)}`}>Open in email</a>
        <span role="status">{copied}</span>
      </div>
      <p className="hint">Haq never sends anything. You do, after checking it.</p>
    </div>
  );
}
