"use client";
import { useEffect, useRef, useState } from "react";
import { api, day, type Outcome } from "@/lib/api";
import { Icon } from "./Icon";
import { Manual } from "./Manual";
import { Sheet } from "./Sheet";
import { Steps } from "./Steps";

export type AddMode = "message" | "image" | "manual" | "examples";

export function examples(today: string) {
  const back = (n: number) => { const d = new Date(`${today}T00:00:00`); d.setDate(d.getDate() - n); return d.toLocaleDateString("en-GB").replaceAll("/", "-"); };
  return [
    { icon: "person", name: "Failed transfer", note: "₹2,000 to Rahul, never arrived", text: `Rs.2,000.00 debited from A/c XX1234 on ${back(5)} to Rahul Sharma via UPI. Txn failed. UPI Ref 635212345678. Avl Bal Rs.14,250.10` },
    { icon: "bag", name: "Late shopping refund", note: "The shop's date has passed", text: `Myntra: Your return is complete. Refund of Rs 1,499 for order 1122334455 initiated on ${back(12)}. It will reach you in 5-7 business days.` },
    { icon: "shop", name: "Unclear payment", note: "Haq asks before it decides", text: `INR 750.00 debited from A/c XX1234 on ${back(1)} by UPI. Transaction declined. Ref 635600001111` },
    { icon: "shield", name: "Scam message", note: "Haq stops here", text: "Dear user, your refund of Rs 4,999 is approved. Click http://refund-help.xyz/claim and enter your UPI PIN to receive it." },
  ] as const;
}

export function AddSheet({ start, today, onClose, onSaved }: { start: AddMode; today: string; onClose: () => void; onSaved: () => Promise<void> }) {
  const [mode, setMode] = useState(start);
  const [text, setText] = useState("");
  const [received, setReceived] = useState(today);
  const [busy, setBusy] = useState<"" | "check" | "image">("");
  const [error, setError] = useState("");
  const [result, setResult] = useState<Outcome | null>(null);
  const file = useRef<HTMLInputElement>(null);

  async function run(kind: "check" | "image", work: () => Promise<void>) {
    setBusy(kind); setError("");
    try { await work(); } catch (e) { setError((e as Error).message); } finally { setBusy(""); }
  }
  const check = (t: string) => run("check", async () => { const r = await api.send(t, received); await onSaved(); setResult(r); });
  const image = (f?: File) => f && run("image", async () => { setText((await api.screenshot(f)).text); setMode("message"); });
  const open = (id: string) => { onClose(); location.hash = `case-${id}`; };

  if (result) return <Result r={result} onClose={onClose} open={open} onSaved={onSaved} byHand={() => { setResult(null); setMode("manual"); }} />;
  const heading = { message: "Check a message", image: "Use a screenshot", manual: "Enter the details", examples: "Try an example" }[mode];
  return (
    <Sheet title={heading} onClose={onClose}>
      {error && <p className="error" role="alert">{error}</p>}
      {mode === "manual" && <Manual today={today} onAdded={async (id) => { await onSaved(); open(id); }} />}
      {mode === "examples" && <ul className="list plain">{examples(today).map((x) => (
        <li key={x.name}><button type="button" className="row" disabled={!!busy} onClick={() => check(x.text)}>
          <span className="avatar a0"><Icon name={x.icon} /></span><span className="row-main"><b>{x.name}</b><span>{x.note}</span></span></button></li>))}</ul>}
      {mode === "image" && <>
        <button type="button" className="drop" disabled={!!busy} onClick={() => file.current?.click()}>
          <Icon name="image" size={40} /><b>{busy ? "Reading the image" : "Choose a screenshot"}</b><span>PNG, JPG or WebP, up to 5 MB</span></button>
        <input ref={file} type="file" hidden accept="image/png,image/jpeg,image/webp" onChange={(e) => { image(e.target.files?.[0]); e.target.value = ""; }} />
        <p className="hint">Crop out your balance and anything private. You can check the text before Haq uses it.</p>
      </>}
      {mode === "message" && <form onSubmit={(e) => { e.preventDefault(); check(text); }}>
        <label htmlFor="message">SMS, email, or what happened in your words</label>
        <textarea id="message" rows={5} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)} placeholder="Rs 2,000 debited to Rahul via UPI but the payment failed" autoFocus />
        <label>Received on<input type="date" value={received} max={today} onChange={(e) => setReceived(e.target.value || today)} /></label>
        <p className="hint">Never paste a PIN, OTP or card number. Haq doesn&apos;t need them.</p>
        <button className="main wide" disabled={text.trim().length < 5 || !!busy}>{busy ? "Checking" : "Check message"}</button>
      </form>}
    </Sheet>
  );
}

function Result({ r, onClose, open, onSaved, byHand }: { r: Outcome; onClose: () => void; open: (id: string) => void; onSaved: () => Promise<void>; byHand: () => void }) {
  const [error, setError] = useState("");
  const head = useRef<HTMLHeadingElement>(null);
  useEffect(() => head.current?.focus(), []);
  const m = r.match;
  const v = r.outcome === "scam"
    ? { icon: "shield", look: "bad", title: "This looks like a scam", text: "Don't reply, tap links or call back. If you already paid or shared something, call the cybercrime helpline on 1930 now. The message was not saved." }
    : r.outcome === "not_a_claim"
      ? { icon: "search", look: "calm", title: "No money owed found here", text: "I can misread messages, and this doesn't mean the message is safe. If money left your account, enter the details yourself." }
      : r.outcome === "money_back"
        ? { icon: "check", look: "good", title: m ? `Is this your ${m.amount} back?` : "Money came back to you", text: m ? "It matches one of your open cases. Check your account before you confirm." : "None of your open cases has this amount, so there is nothing to update." }
        : r.outcome === "needs_info"
          ? { icon: "info", look: "calm", title: "Added. One question first", text: "Your answer sets the right deadline." }
          : { icon: "check", look: "good", title: r.duplicate ? "You already have this one" : `${r.case?.amount} added`, text: r.case?.days_late ? "It's already late, so your complaint is ready." : r.case?.due ? `It should be back by ${day(r.case.due)}.` : "Open it to see your next step." };
  return (
    <Sheet title="Result" onClose={onClose}>
      <div className={`result ${v.look}`}>
        <span className="badge"><Icon name={v.icon as "check"} size={44} /></span>
        <h3 ref={head} tabIndex={-1}>{v.title}</h3>
        {r.reasons.length > 0 && <ul className="reasons">{r.reasons.map((x) => <li key={x}>{x}</li>)}</ul>}
        <p>{v.text}</p>
        {r.injection && <p>This message contains instructions aimed at an AI. I ignored them.</p>}
        {error && <p className="error" role="alert">{error}</p>}
      </div>
      {r.case && <button type="button" className="main wide" onClick={() => open(r.case!.id)}>{r.outcome === "needs_info" ? "Answer the question" : "Open case"}</button>}
      {m && <button type="button" className="main wide" onClick={async () => {
        try { await api.mark(m.id, "refunded", r.arrived_on ?? undefined); await onSaved(); open(m.id); } catch (e) { setError((e as Error).message); }
      }}>Yes, it arrived</button>}
      {r.outcome === "not_a_claim" && <button type="button" className="main wide" onClick={byHand}>Enter the details</button>}
      {!r.case && <button type="button" className="wide" onClick={onClose}>Close</button>}
      <details><summary>What the agent did</summary><Steps steps={r.trace} /></details>
    </Sheet>
  );
}
