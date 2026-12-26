"use client";
import { useEffect, useRef, useState } from "react";
import { api, day, money, type Answers, type Case, type Doc, type Outcome, type Step } from "@/lib/api";
import { useBack } from "@/lib/back";
import { isShop, stillOwed, title } from "@/lib/cases";
import { AskCard } from "./AskCard";
import { Question } from "./CasePage";
import { Icon } from "./Icon";
import { Manual } from "./Manual";
import { Report } from "./Report";

function examples(today: string) {
  const back = (n: number) => { const d = new Date(`${today}T00:00:00`); d.setDate(d.getDate() - n); return d.toLocaleDateString("en-GB").replaceAll("/", "-"); };
  return [
    ["Failed transfer", `Rs.2,000.00 debited from A/c XX1234 on ${back(5)} to Rahul Sharma via UPI. Txn failed. UPI Ref 635212345678. Avl Bal Rs.14,250.10`],
    ["Late refund", `Myntra: Your return is complete. Refund of Rs 1,499 for order 1122334455 initiated on ${back(12)}. It will reach you in 5-7 business days.`],
    ["Friend's payment", `My friend's UPI payment of Rs 3,000 to Sana failed and money was debited on ${back(4)}.`],
    ["हिंदी में", `मैंने ${back(4)} को राहुल को ₹2,000 यूपीआई से भेजे, पैसे कट गए पर उसे नहीं मिले`],
    ["Unclear payment", `INR 750.00 debited from A/c XX1234 on ${back(1)} by UPI. Transaction declined. Ref 635600001111`],
    ["Scam", "Dear user, your refund of Rs 4,999 is approved. Click http://refund-help.xyz/claim and enter your UPI PIN to receive it."],
  ];
}
/** What you were typing, kept if the screen is closed by accident. In memory only. */
let draft = "";
const still = () => typeof matchMedia !== "undefined" && matchMedia("(prefers-reduced-motion: reduce)").matches;

/** Adding a message as a short conversation: you paste, the agent shows each check it made, then asks you to confirm. */
export function AddScreen({ today, file, manual, onClose, onSaved, open }: { today: string; file?: File; manual?: boolean; onClose: () => void; onSaved: () => Promise<void>; open: (id: string) => void }) {
  const box = useRef<HTMLDialogElement>(null);
  const end = useRef<HTMLDivElement>(null);
  const [mode, setMode] = useState<"write" | "file" | "check" | "manual">(manual ? "manual" : file ? "file" : "write");
  const [text, setText] = useState(file || manual ? "" : draft);
  const [received, setReceived] = useState(today);
  const [doc, setDoc] = useState<(Doc & { name: string }) | null>(null);
  const [error, setError] = useState("");
  const [result, setResult] = useState<Outcome | null>(null);
  const [seen, setSeen] = useState(0);
  const [answers, setAnswers] = useState<Answers>({});
  const [example, setExample] = useState(false);
  const [busy, setBusy] = useState(false);

  useBack(onClose);
  useEffect(() => { const d = box.current; if (d && !d.open) d.showModal(); return () => d?.close(); }, []);
  useEffect(() => { if (file) upload(file); }, [file]); // eslint-disable-line react-hooks/exhaustive-deps
  useEffect(() => {
    if (!result || seen >= result.trace.length) return;
    const t = setTimeout(() => setSeen(still() ? result.trace.length : seen + 1), still() ? 0 : 420);
    return () => clearTimeout(t);
  }, [result, seen]);
  const done = !!result && seen >= result.trace.length;
  useEffect(() => { if (mode === "check") end.current?.scrollIntoView({ block: "end", behavior: still() ? "auto" : "smooth" }); }, [seen, done, mode]);

  // Move the reader's place to each new answer, so a screen reader hears it
  useEffect(() => { if (done) box.current?.querySelector<HTMLElement>(".reply h3")?.focus({ preventScroll: true }); }, [done, result]);

  async function upload(f: File) {
    setMode("file"); setError("");
    try {
      if (f.size > 5 * 1024 * 1024) throw new Error("That file is over 5 MB. Try a smaller one.");
      const d = await api.document(f);
      setDoc({ ...d, name: f.name || "Pasted picture" }); setText(d.text); if (d.received_on) setReceived(d.received_on);
    } catch (e) { setError((e as Error).message); }
    setMode("write");
  }
  async function check(message: string, example = false) {
    setText(message); setMode("check"); setError(""); setResult(null); setSeen(0); setAnswers({}); setExample(example);
    try { const r = await api.send(message, received, example); draft = ""; setResult(r); await onSaved(); } catch (e) { setError((e as Error).message); setMode("write"); }
  }
  async function reply(more: Answers) {
    const all = { ...answers, ...more };
    setBusy(true); setError("");
    try { const r = await api.send(text, received, example, all); setAnswers(all); setSeen(r.trace.length); setResult(r); await onSaved(); }
    catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  }
  const again = () => { setMode("write"); setResult(null); setText(""); setDoc(null); setSeen(0); };

  return (
    <dialog ref={box} className="add" aria-label="Add a message" onCancel={(e) => { e.preventDefault(); if (e.target === box.current) onClose(); }}>
      <div className="add-top"><h2>{mode === "check" ? (done ? "What I found" : "Checking") : mode === "manual" ? "Enter the details" : doc ? "Check what I read" : "What happened?"}</h2>
        <button type="button" className="plain" aria-label="Close" onClick={onClose}><Icon name="close" size={28} /></button></div>

      {mode === "file" && <div className="reading"><span className="pulse" /><p role="status"><b>Reading {file?.name ?? "your document"}</b><br />A photo can take up to a minute.</p></div>}

      {mode === "manual" && <div className="add-body"><Manual today={today} onAdded={async (id) => { await onSaved(); open(id); }} /></div>}

      {mode === "write" && <form className="add-body" onSubmit={(e) => { e.preventDefault(); check(text.trim()); }}
        onPaste={(e) => { const f = e.clipboardData.files[0]; if (f) { e.preventDefault(); upload(f); } }}>
        {error && <p className="error" role="alert">{error}</p>}
        {doc && <DocNote doc={doc} />}
        <label className="sr" htmlFor="message">SMS, email, or what happened in your words</label>
        <textarea id="message" className="big" rows={doc ? 8 : 6} maxLength={4000} value={text} onChange={(e) => { setText(e.target.value); draft = e.target.value; }} autoFocus={!doc}
          placeholder="Paste the bank SMS or the shop's email. Or just tell me, in English or Hindi: I sent Rahul ₹2,000 and it never arrived." />
        <label className="when">Received on <input type="date" value={received} max={today} onChange={(e) => setReceived(e.target.value || today)} /></label>
        <div className="tools">
          <button className="main" disabled={text.trim().length < 5}>Check it</button>
          <label className="snap"><Icon name="camera" size={27} /><span className="sr">Add a photo or document</span>
            <input type="file" accept=".pdf,.docx,.eml,.txt,.html,image/*,application/pdf,text/plain,message/rfc822" onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) upload(f); }} /></label>
        </div>
        <p className="hint">Never share a PIN, OTP or card number. Haq doesn&apos;t need them, and it doesn&apos;t keep your files.</p>
        {!doc && <div className="try"><p>No message handy? Try one of these</p>
          <div className="chips">{examples(today).map(([name, t]) => <button key={name} type="button" onClick={() => check(t, true)}>{name}</button>)}</div></div>}
        <button type="button" className="link" onClick={() => setMode("manual")}>Enter the details yourself</button>
      </form>}

      {mode === "check" && <div className="talk">
        <p className="mine">{text}</p>
        <ol className="checks" aria-live="polite">{result?.trace.slice(0, seen).map((s, i) => <Check key={i} s={s} />)}
          {!done && <li className="busy"><span className="pulse" />{result ? "Checking" : "Reading your message"}</li>}</ol>
        {done && result.ask && <AskCard key={result.ask} r={result} ask={result.ask} today={today} busy={busy} error={error} reply={reply} />}
        {done && !result.ask && <Answer key={JSON.stringify(answers)} r={result} today={today} open={open} onSaved={onSaved} onClose={onClose} byHand={() => setMode("manual")} again={again} />}
        {done && <Report text={text} outcome={result.outcome} />}
        <div ref={end} />
      </div>}
    </dialog>
  );
}

const Check = ({ s }: { s: Step }) => <li className={s.ok ? "" : "flag"}><span className="tick"><Icon name={s.ok ? "check" : "info"} size={16} /></span>{s.summary}</li>;

function DocNote({ doc }: { doc: Doc & { name: string } }) {
  return <>
    <p className="doc"><Icon name="file" size={22} /><span><b>{doc.name}</b>{doc.trimmed ? " (only the parts about money)" : ""}</span></p>
    {doc.doubtful.length > 0 ? <p className="warn">I&apos;m not sure about <b>{doc.doubtful.join(", ")}</b>. Compare it with your document and correct it below.</p>
      : doc.scanned && <p className="hint">This came from a picture, so check the amount, date and reference.</p>}
  </>;
}

function Answer({ r, today, open, onSaved, onClose, byHand, again }: { r: Outcome; today: string; open: (id: string) => void; onSaved: () => Promise<void>; onClose: () => void; byHand: () => void; again: () => void }) {
  const [c, setC] = useState<Case | null>(r.case);
  const [fixing, setFixing] = useState(false);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState("");
  const run = (work: () => Promise<unknown>) => async () => {
    setBusy(true); setError("");
    try { await work(); return true; } catch (e) { setError((e as Error).message); return false; } finally { setBusy(false); }
  };
  const oops = error && <p className="error" role="alert">{error}</p>;
  const m = r.match;

  if (r.outcome === "scam") return <div className="reply red"><h3 tabIndex={-1}>This looks like a scam</h3>
    <ul>{r.reasons.map((x) => <li key={x}>{x}</li>)}</ul>
    <p>Don&apos;t reply, tap links or call back. If you already paid or shared something, call the cybercrime helpline on 1930 now. The message was not saved.</p>
    <button type="button" onClick={onClose}>Close</button></div>;
  if (r.outcome === "help" && r.advice) return <Help a={r.advice} byHand={byHand} onClose={onClose} again={again} />;
  if (r.outcome === "several") return <div className="reply"><h3 tabIndex={-1}>Tracking {r.cases.length} payment{r.cases.length === 1 ? "" : "s"}</h3>
    <dl>{r.cases.map((x) => <div key={x.id}><dt>{title(x)}</dt><dd>{money(stillOwed(x) || x.amount_paise)}</dd></div>)}</dl>
    <p>Open each one to check the details.</p><button type="button" className="main" onClick={onClose}>See them</button></div>;
  if (r.outcome === "money_back" && m && r.partial) return <div className="reply yellow"><h3 tabIndex={-1}>Is this part of your {money(m.left_paise)} refund?</h3>
    <p>{m.party ?? "The shop"} sent {r.arrived}. {money(m.left_paise - (r.arrived_paise ?? 0))} would still be due.</p>{oops}
    {([["partial", "Yes, more is due"], ["settled", "Yes, that's all of it"]] as const).map(([what, name]) => <button key={what} type="button" className={what === "partial" ? "main" : ""} disabled={busy}
      onClick={run(async () => { await api.mark(m.id, what, r.arrived_on && r.arrived_on >= m.event_date ? r.arrived_on : undefined, (r.arrived_paise ?? 0) / 100); await onSaved(); open(m.id); })}>{name}</button>)}
    <button type="button" className="quiet" onClick={onClose}>No, it&apos;s something else</button></div>;
  if (r.outcome === "not_a_claim") return <div className="reply"><h3 tabIndex={-1}>I don&apos;t see money owed here</h3>
    <p>I can misread messages, and this doesn&apos;t mean the message is safe. If money left your account, give me the details yourself.</p>
    <button type="button" className="main" onClick={byHand}>Enter the details</button><button type="button" onClick={again}>Try another message</button></div>;
  if (r.outcome === "money_back") return <div className="reply green"><h3 tabIndex={-1}>{m ? `Is this your ${m.amount} back?` : "Money came back to you"}</h3>
    <p>{m ? `It matches your open payment${m.party ? ` with ${m.party}` : ""}. Check your account before you confirm.` : "None of your open payments has this amount, so there is nothing to update."}</p>{oops}
    {m && <button type="button" disabled={busy} onClick={run(async () => { await api.mark(m.id, "refunded", r.arrived_on ?? undefined); await onSaved(); open(m.id); })}>Yes, it arrived</button>}
    <button type="button" className={m ? "quiet" : ""} onClick={onClose}>{m ? "Not yet" : "Close"}</button></div>;
  if (!c) return null;
  if (fixing) return <div className="reply"><h3 tabIndex={-1}>Fix the details</h3><Manual today={today} c={c} onAdded={async (id) => { await onSaved(); open(id); }} /></div>;
  if (c.question) return <div className="reply yellow">
    <Question key={c.question} c={c} busy={busy} act={(work) => run(async () => { const n = (await work()) as Case; setC(n); await onSaved(); })} />{oops}</div>;

  const rows: [string, string | null][] = [
    [isShop(c) ? "Refund" : c.kind === "atm_cash" ? "Taken by the ATM" : "Never arrived", c.amount],
    [`${c.days_late} day${c.days_late === 1 ? "" : "s"} late`, c.compensation_paise ? c.compensation : null],
    [isShop(c) ? "Started on" : "Paid on", day(c.event_date) + (c.date_assumed ? " (assumed)" : "")],
    ["Due back by", c.due && (c.due_about ? "about " : "") + day(c.due)], [isShop(c) ? "Order" : "Reference", c.reference]];
  return <div className="reply">
    <p>{title(c)}</p><p className="reply-sum">{money(stillOwed(c))}</p>
    <dl>{rows.filter(([, v]) => v).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>
    {r.injection && <p>This message contains instructions aimed at an AI. I ignored them.</p>}{oops}
    {r.duplicate ? <><h3 tabIndex={-1}>You already have this one</h3><button type="button" className="main" onClick={() => open(c.id)}>Open it</button></> : <>
      <h3 tabIndex={-1}>Did I read this right?</h3>
      <button type="button" className="main" disabled={busy} onClick={run(async () => { await api.confirm(c.id); await onSaved(); open(c.id); })}>Yes, track it</button>
      <div className="pick"><button type="button" onClick={() => setFixing(true)}>Fix it</button>
        <button type="button" disabled={busy} onClick={run(async () => { await api.remove(c.id); await onSaved(); onClose(); })}>Not owed to me</button></div></>}
  </div>;
}

function Help({ a, byHand, onClose, again }: { a: NonNullable<Outcome["advice"]>; byHand: () => void; onClose: () => void; again: () => void }) {
  const [copied, setCopied] = useState("");
  return <div className={`reply${a.urgent ? " red" : ""}`}><h3 tabIndex={-1}>{a.title}</h3>
    {a.steps.length > 1 ? <ol>{a.steps.map((x) => <li key={x}>{x}</li>)}</ol> : <p>{a.steps[0]}</p>}
    {a.forward && <><blockquote>{a.forward}</blockquote>
      <button type="button" className="main" onClick={async () => { try { await navigator.clipboard.writeText(a.forward!); setCopied("Copied"); } catch { setCopied("Couldn't copy. Select the text instead."); } }}>Copy the message</button>
      <p role="status">{copied}</p></>}
    {a.urgent && <a className="button" href="tel:1930">Call 1930</a>}
    {a.url && <p><a href={a.url} target="_blank" rel="noreferrer">{a.source}</a></p>}
    {a.form && <button type="button" className="main" onClick={byHand}>Enter the details</button>}
    {a.form && <button type="button" onClick={again}>Paste it again</button>}
    {!a.form && <button type="button" className={a.urgent ? "quiet" : ""} onClick={onClose}>Close</button>}</div>;
}
