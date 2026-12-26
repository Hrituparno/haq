"use client";
import { useEffect, useState } from "react";
import { api, day, money, type Case } from "@/lib/api";
import { isShop, late, lead, look, passed, short, stages, stillOwed, title } from "@/lib/cases";
import { Icon } from "./Icon";
import { Manual } from "./Manual";
import { Sheet } from "./Sheet";
import { Steps } from "./Steps";

export type Act = (work: () => Promise<unknown>) => () => Promise<boolean>;

export function CasePage({ c, today, onChange, onBack }: { c: Case; today: string; onChange: () => Promise<void>; onBack: () => void }) {
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const [sheet, setSheet] = useState<"" | "letter" | "returned" | "delete" | "fix">("");
  const act: Act = (work) => async () => {
    setBusy(true); setError("");
    try { await work(); await onChange(); return true; } catch (e) { setError((e as Error).message); if (/already deleted/.test((e as Error).message)) await onChange().catch(() => {}); return false; } finally { setBusy(false); }
  };
  const [head, text] = next(c);
  const amount = c.status === "closed" ? (c.reached_on ? c.amount : money(c.back_paise)) : c.status === "needs_info" ? c.amount ?? "How much?" : money(stillOwed(c));
  const remind = act(async () => {
    const url = URL.createObjectURL(await api.reminder(c.id));
    const a = document.createElement("a"); a.href = url; a.download = "haq-reminder.ics"; a.click();
    setTimeout(() => URL.revokeObjectURL(url), 5000);
  });

  return (
    <article className={`page ${look(c)}`}>
      <div className="page-top">
        <button type="button" className="plain back" aria-label="Back" onClick={onBack}><Icon name="back" size={28} /></button>
        <button type="button" className="plain" onClick={() => setSheet("fix")}>Fix details</button>
      </div>
      <header>
        <h1>{lead(c)}</h1>
        <p className={`giant${(amount ?? "").length > 8 ? " long" : ""}`}>{amount}</p>
        {c.sample && <p>Demo payment</p>}
      </header>
      {c.compensation_paise > 0 && c.status !== "closed" && <Coins c={c} />}
      {c.status === "waiting" && <div className="wait"><p><span>{day(c.event_date)}</span><span>{day(c.due!)}</span></p>
        <div className="bar" role="img" aria-label={`Today is ${day(today)}`}><i style={{ width: `${passed(c, today) * 100}%` }} /></div></div>}

      <div className="panel">
        <section aria-label="Next step">
          {c.unconfirmed && c.status !== "needs_info" && <><h2>Did I read this right?</h2>
            <p>{title(c)}, {c.amount}, {isShop(c) ? "refund started" : "paid"} on {day(c.event_date)}. I won&apos;t count it until you say so.</p>
            <button type="button" className="main wide" disabled={busy} onClick={act(() => api.confirm(c.id))}>Yes, track it</button>
            <button type="button" className="wide" onClick={() => setSheet("fix")}>Fix the details</button></>}
          {c.unconfirmed && c.status !== "needs_info" ? null : <>
          {c.status === "needs_info" ? <Question key={c.question} c={c} act={act} busy={busy} /> : <><h2>{head}</h2><p>{text}</p></>}
          {c.date_assumed && !c.refunded_on && <p className="hint">The message had no date, so I used the day you received it.</p>}
          {error && !sheet && <p className="error" role="alert">{error}</p>}
          {c.letter && <button type="button" className="main wide" onClick={() => setSheet("letter")}>Read and send</button>}
          {c.status === "waiting" && <button type="button" className="main wide" disabled={busy} onClick={remind}>Remind me in my calendar</button>}
          {c.status === "compensation" && <>
            {c.asked_on && !c.ask_refused_on && !c.ask_raised_on && <button type="button" className="wide" disabled={busy} onClick={act(() => api.mark(c.id, "refused"))}>They refused</button>}
            <button type="button" className="wide" disabled={busy} onClick={act(() => api.mark(c.id, "compensated"))}>I got the extra money</button>
            <button type="button" className="link" disabled={busy} onClick={act(() => api.mark(c.id, "dropped"))}>Stop chasing this</button></>}
          {(c.status === "complained" || (c.status === "escalate" && !c.refused_on)) && <button type="button" className="wide" disabled={busy} onClick={act(() => api.mark(c.id, "refused"))}>They refused</button>}
          {!c.refunded_on && !c.reached_on && c.status !== "needs_info" && <button type="button" className="wide" onClick={() => setSheet("returned")}>The money came back</button>}
          {c.undo && <button type="button" className="link" disabled={busy} onClick={act(() => api.undo(c.id))}>Undo: {c.undo}</button>}
          </>}
        </section>
        <section><h2>Progress</h2>
          <ol className="stages">{stages(c).map((s) => <li key={s.name} className={s.state}>
            <span className="dot">{s.state === "done" && <Icon name="check" size={16} />}</span><b>{s.name}</b>{s.note && <span>{s.note}</span>}
            <span className="sr">{{ done: "Done", now: "Current step", next: "Not reached yet" }[s.state]}</span></li>)}</ol></section>
        <section className="more">
          {c.reference && <p className="fact"><span>{isShop(c) ? "Order number" : "Reference number"}</span><b>{c.reference}</b></p>}
          {c.rule && <details><summary>The rule behind this</summary><p>{c.rule.plain}</p><p><a href={c.rule.url} target="_blank" rel="noreferrer">{c.rule.source}</a></p></details>}
          <details><summary>What the agent did</summary><Steps steps={c.trace} /></details>
          <details><summary>History</summary><ul className="history">{c.events.map((e, i) => <li key={i}><time>{day(e.on)}</time> {e.text}</li>)}</ul></details>
          <details><summary>Original message</summary><blockquote>{c.message}</blockquote></details>
          <button type="button" className="link danger" onClick={() => setSheet("delete")}>Delete this payment</button>
        </section>
      </div>

      {sheet === "letter" && c.letter && <Sheet title="Your complaint" onClose={() => setSheet("")}>
        <Letter c={c} error={error} busy={busy} sent={async () => {
          if (await act(() => api.mark(c.id, c.status === "escalate" || (c.status === "compensation" && c.asked_on) ? "escalated" : c.status === "compensation" ? "asked" : "complained"))()) setSheet("");
        }} /></Sheet>}
      {sheet === "returned" && <Sheet title="The money came back" onClose={() => setSheet("")}>
        <Returned c={c} today={today} error={error} busy={busy} save={async (what, on, rupees) => { if (await act(() => api.mark(c.id, what, on, rupees))()) setSheet(""); }} /></Sheet>}
      {sheet === "fix" && <Sheet title="Fix the details" onClose={() => setSheet("")}><Manual today={today} c={c} onAdded={async () => { await onChange(); setSheet(""); }} /></Sheet>}
      {sheet === "delete" && <Sheet title="Delete this payment?" onClose={() => setSheet("")}>
        <p>This removes the message and its history. It can&apos;t be undone.</p>
        {error && <p className="error" role="alert">{error}</p>}
        <button type="button" className="main bad wide" disabled={busy} onClick={async () => { onBack(); await act(() => api.remove(c.id))(); }}>Delete payment</button>
        <button type="button" className="wide" onClick={() => setSheet("")}>Keep it</button></Sheet>}
    </article>
  );
}

/** One coin for each late day. Older days share the first coin, and tomorrow's is still an outline. */
function Coins({ c }: { c: Case }) {
  const daily = c.compensation_paise / c.days_late;
  const single = Math.min(c.days_late, 4), older = c.days_late - single;
  const date = (n: number) => { const d = new Date(`${c.due}T00:00:00Z`); d.setUTCDate(d.getUTCDate() + n); return short(d.toISOString().slice(0, 10)); };
  const coins = Array.from({ length: single }, (_, i) => ({ amount: money(daily), label: date(c.days_late - single + 1 + i) }));
  if (older) coins.splice(0, 1, { amount: money(daily * (older + 1)), label: `${older + 1} days` });
  return (
    <div className="coins-box">
      <p><b>{money(daily)} for every day late</b><span>Due {short(c.due!)}</span></p>
      <ul className="coins">{coins.map((x, i) => <li key={x.label} style={{ animationDelay: `${i * 70}ms` }}><b className={x.amount.length > 5 ? "tight" : ""}>{x.amount}</b><span>{x.label}</span></li>)}
        {!c.refunded_on && <li className="soon" style={{ animationDelay: `${single * 70}ms` }}><b>+{daily / 100}</b><span>Tomorrow</span></li>}</ul>
    </div>
  );
}

function next(c: Case): [string, string] {
  switch (c.status) {
    case "waiting": return ["Nothing to do yet", `If it isn't back after ${day(c.due!)}, your complaint will be ready here.`];
    case "no_date": if (c.reason) return ["Your complaint is written", c.reason === "store_credit" ? "It asks for money instead of store credit. Check it and send it to the grievance officer." : "It asks the shop to look again and explain its decision. Check it and send it to the grievance officer."];
      return ["Ask for a date", "The shop gave none, so write to its grievance officer. It has one month to settle your complaint."];
    case "overdue": return ["Your complaint is written", c.kind === "wallet_payment" ? "Check it and send it to your wallet company." : isShop(c) ? "Check it and send it to the shop's grievance officer. It has one month to settle this."
      : "Check it and send it to your bank. If 30 days pass without a reply, the RBI Ombudsman is next, for free."];
    case "complained": return ["Now they have to answer", `If they refuse, tell me and you can go higher at once. If they don't settle it, you can go to the ${c.higher.title} from ${day(c.can_escalate_from!)}.`];
    case "escalate": return ["Take it higher", `You can now go to the ${c.higher.title}, for free.${c.escalate_by ? ` File by ${day(c.escalate_by)} to be safe.` : ""}`];
    case "escalated": return ["Nothing to do yet", "Tell me when the money arrives."];
    case "compensation":
      if (c.ask_raised_on) return ["The Ombudsman has your claim", "Tell me when the extra money arrives."];
      if (c.asked_on && c.letter) return ["Take the claim higher", c.ask_refused_on ? "The bank refused, so you can go to the RBI Ombudsman now, for free." : "30 days have passed. You can go to the RBI Ombudsman now, for free."];
      if (c.asked_on) return ["Now they have to answer", `If they refuse, tell me and you can go higher at once. If they don't reply, you can go to the RBI Ombudsman from ${day(c.claim_from!)}.`];
      return ["Ask for the rest", `Check your statement first. The bank should have added ${c.compensation} for being ${late(c)}.`];
    default: if (c.reached_on) return ["All settled", c.days_late ? "It got there late. The RBI circular says the penalty for a late transfer goes to the person receiving it, so they can ask their bank about it." : "It got there after all."];
      return ["All settled", c.dropped_on ? "The money is back. You chose not to chase the extra." : c.days_late ? "The money is back with you." : "The money came back on time."];
  }
}

export function Question({ c, act, busy }: { c: Case; act: Act; busy: boolean }) {
  const [v, setV] = useState("");
  const say = (x: string) => act(() => api.answer(c.id, x));
  if (c.question === "payee") return <>
    <p><b>Who were you paying?</b> A failed payment to a person is due back in 1 day, and to a shop in 5 days.</p>
    <div className="pick">
      <button type="button" disabled={busy} onClick={say("person")}>A person</button>
      <button type="button" disabled={busy} onClick={say("shop")}>A shop</button>
    </div></>;
  const amount = c.question === "amount";
  return <form onSubmit={(e) => { e.preventDefault(); say(v)(); }}>
    <label>{amount ? "How much was it, in rupees?" : "What date did the shop promise the refund by?"}
      <input type={amount ? "text" : "date"} inputMode={amount ? "decimal" : undefined} value={v} onChange={(e) => setV(e.target.value)} required /></label>
    <button className="main wide" disabled={busy}>Save</button>
    {!amount && <button type="button" className="wide" disabled={busy} onClick={say("none")}>It gave no date</button>}
  </form>;
}

function Letter({ c, sent, busy, error }: { c: Case; sent: () => void; busy: boolean; error: string }) {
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
    <button type="button" className="main wide" disabled={busy} onClick={sent}>I sent this</button>
  </>;
}

function Returned({ c, today, save, busy, error }: { c: Case; today: string; save: (what: string, on: string, rupees?: number) => void; busy: boolean; error: string }) {
  const [on, setOn] = useState(today);
  const [rupees, setRupees] = useState(String(c.left_paise / 100));
  useEffect(() => setOn(today), [today]);
  const shop = isShop(c), n = Number(rupees), less = shop && n > 0 && Math.round(n * 100) < c.left_paise;
  const to = c.kind === "upi_transfer" || c.kind === "imps_transfer";
  return <form onSubmit={(e) => { e.preventDefault(); if (!less) save("refunded", on); }}>
    {shop && <label>How much came back, in rupees?<input type="number" min="0.01" step="0.01" max={c.left_paise / 100} inputMode="decimal" value={rupees} onChange={(e) => setRupees(e.target.value)} required /></label>}
    <label>Which day did it arrive?<input type="date" value={on} min={c.event_date} max={today} onChange={(e) => setOn(e.target.value)} required /></label>
    {!shop && <p className="hint">The day matters. If it came late, more may be due.</p>}
    {error && <p className="error" role="alert">{error}</p>}
    {less ? <><p><b>{money(c.left_paise - Math.round(n * 100))} is missing.</b> Is it still due?</p>
      <div className="pick"><button type="button" className="main" disabled={busy} onClick={() => save("partial", on, n)}>Yes, more is due</button>
        <button type="button" disabled={busy} onClick={() => save("settled", on, n)}>No, that&apos;s all</button></div></>
      : <button className="main wide" disabled={busy}>Save</button>}
    {to && <button type="button" className="link" disabled={busy} onClick={() => save("reached", on)}>It reached {c.party ?? "the other person"} instead</button>}
  </form>;
}
