"use client";
import { useEffect, useRef, useState } from "react";
import { api, day, type Case, type Doc, type Outcome } from "@/lib/api";
import { Icon, type IconName } from "./Icon";
import { isShop } from "@/lib/cases";
import { Manual } from "./Manual";
import { Sheet } from "./Sheet";
import { Steps } from "./Steps";

export type AddMode = "message" | "file" | "manual" | "examples";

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
  const [busy, setBusy] = useState<"" | "check" | "file">("");
  const [error, setError] = useState("");
  const [result, setResult] = useState<Outcome | null>(null);
  const [doc, setDoc] = useState<(Doc & { name: string }) | null>(null);
  const [over, setOver] = useState(false);
  const file = useRef<HTMLInputElement>(null);

  async function run(kind: "check" | "file", work: () => Promise<void>) {
    setBusy(kind); setError("");
    try { await work(); } catch (e) { setError((e as Error).message); } finally { setBusy(""); }
  }
  const check = (t: string, example = false) => run("check", async () => { const r = await api.send(t, received, example); await onSaved(); setResult(r); });
  const upload = (f?: File) => f && !busy && run("file", async () => {
    if (f.size > 5 * 1024 * 1024) throw new Error("That file is over 5 MB. Try a smaller one.");
    const d = await api.document(f);
    setDoc({ ...d, name: f.name || "Pasted picture" }); setText(d.text); if (d.received_on) setReceived(d.received_on); setMode("message");
  });
  const picker = <input ref={file} type="file" hidden accept=".pdf,.docx,.eml,.txt,.html,image/*,application/pdf,text/plain,message/rfc822" onChange={(e) => { upload(e.target.files?.[0]); e.target.value = ""; }} />;
  const open = (id: string) => { onClose(); location.hash = `case-${id}`; };

  if (result) return <Result today={today} r={result} onClose={onClose} open={open} onSaved={onSaved} byHand={() => { setResult(null); setMode("manual"); }} />;
  const heading = { message: doc ? "Check what I read" : "Check a message", file: "Upload a document", manual: "Enter the details", examples: "Try an example" }[mode];
  return (
    <Sheet title={heading} onClose={onClose}>
      {error && <p className="error" role="alert">{error}</p>}
      {mode === "manual" && <Manual today={today} onAdded={async (id) => { await onSaved(); open(id); }} />}
      {mode === "examples" && <ul className="list plain">{examples(today).map((x) => (
        <li key={x.name}><button type="button" className="row" disabled={!!busy} onClick={() => check(x.text, true)}>
          <span className="avatar a0"><Icon name={x.icon} /></span><span className="row-main"><b>{x.name}</b><span>{x.note}</span></span></button></li>))}</ul>}
      {picker}
      {mode === "file" && <>
        <button type="button" className={`drop${over ? " over" : ""}${busy ? " working" : ""}`} disabled={!!busy} onClick={() => file.current?.click()}
          onDragOver={(e) => { e.preventDefault(); setOver(true); }} onDragLeave={() => setOver(false)}
          onDrop={(e) => { e.preventDefault(); setOver(false); upload(e.dataTransfer.files[0]); }}>
          <span className="pages" aria-hidden="true"><Icon name="image" size={26} /><Icon name="file" size={34} /><Icon name="message" size={26} /></span>
          <b role="status">{busy ? "Reading your document" : "Choose a document"}</b>
          <span>{busy ? "This can take up to a minute" : "PDF, photo, screenshot, email, Word or text"}</span></button>
        <p className="hint">Up to 5 MB. Haq reads the file once and doesn&apos;t keep it. You can check the text before anything happens.</p>
      </>}
      {mode === "message" && <form onSubmit={(e) => { e.preventDefault(); check(text); }}
        onPaste={(e) => { const f = e.clipboardData.files[0]; if (f) { e.preventDefault(); upload(f); } }}>
        {doc && <DocCard doc={doc} again={() => file.current?.click()} busy={busy === "file"} />}
        <label htmlFor="message">{doc ? "Text from your document" : "SMS, email, or what happened in your words"}</label>
        <textarea id="message" rows={doc ? 7 : 5} maxLength={4000} value={text} onChange={(e) => setText(e.target.value)} placeholder="Rs 2,000 debited to Rahul via UPI but the payment failed" autoFocus={!doc} />
        <label>Received on<input type="date" value={received} max={today} onChange={(e) => setReceived(e.target.value || today)} /></label>
        <p className="hint">Never share a PIN, OTP or card number. Haq doesn&apos;t need them.</p>
        <button className="main wide" disabled={text.trim().length < 5 || !!busy}>{busy === "check" ? "Checking" : "Check message"}</button>
        {!doc && <button type="button" className="wide" onClick={() => setMode("file")}><Icon name="file" size={20} /> Upload a document instead</button>}
      </form>}
    </Sheet>
  );
}

const kinds: Record<Doc["kind"], [IconName, string]> = { pdf: ["file", "PDF"], image: ["image", "Picture"], email: ["message", "Email"], word: ["file", "Word file"], text: ["file", "Text file"] };

function DocCard({ doc, again, busy }: { doc: Doc & { name: string }; again: () => void; busy: boolean }) {
  const [icon, kind] = kinds[doc.kind];
  const look = doc.doubtful.length > 0;
  return <>
    <div className="doc"><span className="avatar a0"><Icon name={icon} /></span>
      <span className="row-main"><b>{doc.name}</b><span>{kind}{doc.trimmed ? ", only the parts about money" : ""}</span></span>
      <button type="button" className="link" disabled={busy} onClick={again}>{busy ? "Reading" : "Change"}</button></div>
    {look ? <p className="warn"><Icon name="search" size={20} /><span>I&apos;m not sure about <b>{doc.doubtful.join(", ")}</b>. Compare it with your document and correct it below.</span></p>
      : doc.scanned && <p className="hint">Read from a picture, so check the amount, date and reference.</p>}
  </>;
}

/** The facts Haq took from the message, laid out like a payment receipt. */
function Receipt({ c }: { c: Case }) {
  const rows: [string, string | null][] = [[isShop(c) ? "Shop" : "Paid to", c.party], [isShop(c) ? "Refund started" : "Paid on", day(c.event_date) + (c.date_assumed ? " (assumed)" : "")],
    [isShop(c) ? "Order number" : "UPI reference", c.reference], ["Due back by", c.due && day(c.due)], ["Possible compensation", c.compensation_paise ? c.compensation : null]];
  return <dl className="receipt">{rows.filter(([, v]) => v).map(([k, v]) => <div key={k}><dt>{k}</dt><dd>{v}</dd></div>)}</dl>;
}

function Result({ today, r, onClose, open, onSaved, byHand }: { today: string; r: Outcome; onClose: () => void; open: (id: string) => void; onSaved: () => Promise<void>; byHand: () => void }) {
  const [error, setError] = useState("");
  const [fixing, setFixing] = useState(false);
  const head = useRef<HTMLHeadingElement>(null);
  useEffect(() => head.current?.focus(), []);
  const m = r.match;
  if (fixing && r.case) return <Sheet title="Fix the details" onClose={onClose}><Manual today={today} c={r.case} onAdded={async (id) => { await onSaved(); open(id); }} /></Sheet>;
  const v = r.outcome === "scam"
    ? { icon: "shield", look: "bad", title: "This looks like a scam", text: "Don't reply, tap links or call back. If you already paid or shared something, call the cybercrime helpline on 1930 now. The message was not saved." }
    : r.outcome === "not_a_claim"
      ? { icon: "search", look: "calm", title: "No money owed found here", text: "I can misread messages, and this doesn't mean the message is safe. If money left your account, enter the details yourself." }
      : r.outcome === "money_back"
        ? { icon: "check", look: "good", title: m ? `Is this your ${m.amount} back?` : "Money came back to you", text: m ? "It matches one of your open cases. Check your account before you confirm." : "None of your open cases has this amount, so there is nothing to update." }
        : r.outcome === "needs_info"
          ? { icon: "info", look: "calm", title: "One question first", text: "Your answer sets the right deadline." }
          : { icon: "check", look: "good", title: r.duplicate ? "You already have this one" : `${r.case?.amount} to get back`, text: r.case?.days_late ? "It's already late, so your complaint is ready." : r.case?.due ? `It should be back by ${day(r.case.due)}.` : "Open it to see your next step." };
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
      {r.case && <Receipt c={r.case} />}
      {r.case && (r.duplicate ? <button type="button" className="main wide" onClick={() => open(r.case!.id)}>Open case</button> : <>
        <p className="ask">{r.outcome === "needs_info" ? "Is the rest right?" : "Did I read this right?"}</p>
        <button type="button" className="main wide" onClick={() => open(r.case!.id)}>{r.outcome === "needs_info" ? "Yes, answer the question" : "Yes, track it"}</button>
        <div className="pick"><button type="button" onClick={() => setFixing(true)}>Fix details</button>
          <button type="button" onClick={async () => { try { await api.remove(r.case!.id); await onSaved(); onClose(); } catch (e) { setError((e as Error).message); } }}>Not owed to me</button></div></>)}
      {m && <button type="button" className="main wide" onClick={async () => {
        try { await api.mark(m.id, "refunded", r.arrived_on ?? undefined); await onSaved(); open(m.id); } catch (e) { setError((e as Error).message); }
      }}>Yes, it arrived</button>}
      {r.outcome === "not_a_claim" && <button type="button" className="main wide" onClick={byHand}>Enter the details</button>}
      {!r.case && <button type="button" className="wide" onClick={onClose}>Close</button>}
      <details><summary>What the agent did</summary><Steps steps={r.trace} /></details>
    </Sheet>
  );
}
