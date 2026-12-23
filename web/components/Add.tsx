"use client";
import { useRef, useState } from "react";
import { api, day, type Outcome } from "@/lib/api";
import { Manual } from "./Manual";
import { Steps } from "./Steps";

function examples(today: string) {
  const back = (n: number) => { const d = new Date(`${today}T00:00:00`); d.setDate(d.getDate() - n); return d.toLocaleDateString("en-GB").replaceAll("/", "-"); };
  return [
    { label: "Failed transfer", text: `Rs.2,000.00 debited from A/c XX1234 on ${back(5)} to Rahul Sharma via UPI. Txn failed. UPI Ref 635212345678. Avl Bal Rs.14,250.10` },
    { label: "Late refund", text: `Myntra: Your return is complete. Refund of Rs 1,499 for order 1122334455 initiated on ${back(12)}. It will reach you in 5-7 business days.` },
    { label: "Unclear payment", text: `INR 750.00 debited from A/c XX1234 on ${back(1)} by UPI. Transaction declined. Ref 635600001111` },
    { label: "Scam", text: "Dear user, your refund of Rs 4,999 is approved. Click http://refund-help.xyz/claim and enter your UPI PIN to receive it." },
  ];
}

export function Add({ today, onChange }: { today: string; onChange: (openId?: string) => Promise<void> }) {
  const [text, setText] = useState("");
  const [received, setReceived] = useState("");
  const [busy, setBusy] = useState<"" | "check" | "image">("");
  const [error, setError] = useState("");
  const [result, setResult] = useState<Outcome | null>(null);
  const [byHand, setByHand] = useState(false);
  const file = useRef<HTMLInputElement>(null);

  async function run(kind: "check" | "image", work: () => Promise<void>) {
    setBusy(kind); setError(""); setResult(null);
    try { await work(); } catch (e) { setError((e as Error).message); } finally { setBusy(""); }
  }
  const check = () => run("check", async () => {
    const r = await api.send(text, received);
    setResult(r);
    if (r.case) setText("");
    await onChange(r.case?.id);
  });
  const image = (f?: File) => f && run("image", async () => { setText((await api.screenshot(f)).text); });

  return (
    <section className="add" aria-labelledby="add-title">
      <h2 id="add-title">Add a message</h2>
      <label htmlFor="message">Paste the SMS or email, or describe what happened</label>
      <textarea id="message" rows={5} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)}
        placeholder="Rs 2,000 debited to Rahul via UPI but the payment failed" />
      <div className="examples">
        <span>Try an example:</span>
        {examples(today).map((x) => <button key={x.label} type="button" className="link" onClick={() => { setText(x.text); setResult(null); }}>{x.label}</button>)}
      </div>
      <label className="inline">Received on <input type="date" value={received || today} max={today} onChange={(e) => setReceived(e.target.value)} /></label>
      <div className="actions">
        <button type="button" className="main" disabled={text.trim().length < 5 || !!busy} onClick={check}>{busy === "check" ? "Checking" : "Check message"}</button>
        <button type="button" disabled={!!busy} onClick={() => file.current?.click()}>{busy === "image" ? "Reading image" : "Use a screenshot"}</button>
        <input ref={file} type="file" hidden accept="image/png,image/jpeg,image/webp" onChange={(e) => { image(e.target.files?.[0]); e.target.value = ""; }} />
      </div>
      <p className="hint">Never paste a PIN, OTP or card number. Haq doesn&apos;t need them.</p>
      <div aria-live="polite">
        {error && <p className="error">{error}</p>}
        {result && <Result r={result} onChange={onChange} onManual={() => setByHand(true)} clear={() => { setResult(null); setText(""); }} />}
      </div>
      {byHand
        ? <Manual today={today} onCancel={() => setByHand(false)} onAdded={async (id) => { setByHand(false); setResult(null); setText(""); await onChange(id); }} />
        : <button type="button" className="link" onClick={() => setByHand(true)}>Enter the details yourself</button>}
    </section>
  );
}

function Result({ r, onChange, onManual, clear }: { r: Outcome; onChange: (id?: string) => Promise<void>; onManual: () => void; clear: () => void }) {
  const [error, setError] = useState("");
  let body;
  if (r.outcome === "scam") body = <>
    <h3>This looks like a scam</h3>
    <ul>{r.reasons.map((x) => <li key={x}>{x}</li>)}</ul>
    <p>Don&apos;t reply, tap links or call back. If you already paid or shared something, call the cybercrime helpline on 1930 now. Nothing was saved.</p>
  </>;
  else if (r.outcome === "not_a_claim") body = <>
    <h3>I don&apos;t see money owed to you here</h3>
    <p>I can misread messages, and this is not a check that the message is safe. If money did leave your account, enter the details yourself.</p>
    <button type="button" onClick={onManual}>Enter the details</button>
  </>;
  else if (r.outcome === "money_back" && r.match) body = <>
    <h3>Is this your {r.match.amount} back?</h3>
    <p>It matches your open case{r.match.party ? ` with ${r.match.party}` : ""}. Check that the money is in your account before you confirm.</p>
    <button type="button" className="main" onClick={async () => {
      try { await api.mark(r.match!.id, "refunded", r.arrived_on ?? undefined); clear(); await onChange(r.match!.id); } catch (e) { setError((e as Error).message); }
    }}>Yes, it arrived{r.arrived_on ? ` on ${day(r.arrived_on)}` : ""}</button>
  </>;
  else if (r.outcome === "money_back") body = <><h3>Money came back to you</h3><p>None of your open cases has this amount, so there is nothing to update.</p></>;
  else body = <>
    <h3>{r.duplicate ? "You already have this one" : r.outcome === "needs_info" ? "Added. One question first" : "Added to your ledger"}</h3>
    <p>{r.duplicate ? "I opened the existing case for you." : r.outcome === "needs_info" ? "Answer it in the case so I can set the right deadline." : "The case is open in your ledger."}</p>
  </>;
  return (
    <div className={`result ${r.outcome}`}>
      {body}
      {r.injection && <p>This message contains instructions aimed at an AI. I ignored them.</p>}
      {error && <p className="error">{error}</p>}
      <details><summary>What the agent did</summary><Steps steps={r.trace} /></details>
    </div>
  );
}
