"use client";
import { useEffect, useState } from "react";
import { api, type Accuracy } from "@/lib/api";
import { Sheet } from "./Sheet";

const rows: [string, string][] = [["type", "Understood what happened"], ["amount", "Right amount"], ["date", "Right date"], ["promise", "Right refund deadline"], ["scam", "Scams caught"]];

export function About({ onWiped }: { onWiped: () => Promise<void> }) {
  const [a, setA] = useState<Accuracy | null>(null);
  const [ask, setAsk] = useState(false);
  const [error, setError] = useState("");
  useEffect(() => { api.accuracy().then(setA).catch(() => {}); }, []);
  const all = a?.readers ?? [];
  return (
    <div className="about">
      <h1>How Haq works</h1>
      <section className="block"><h2>What happens to a message</h2>
        <ol className="how">
          <li><b>Checks for scams</b><span>Risky messages stop here and are not saved.</span></li>
          <li><b>Reads the message</b><span>Any fact that isn&apos;t in the message is dropped. Then you confirm or fix the rest.</span></li>
          <li><b>Finds the rule</b><span>Deadlines and amounts are calculated in code from official rules, never guessed.</span></li>
          <li><b>Watches the date</b><span>When the money is late, your complaint is ready. You send it.</span></li>
        </ol></section>
      {all.length > 0 && <section className="block"><h2>How often it&apos;s right</h2>
        <p>Tested on {all[0].heldout.messages} made-up messages Haq was never tuned on. It makes mistakes, so you confirm every payment.</p>
        {all.map((x) => { const no = x.heldout.checks.false_claim; return <div key={x.reader}>
          {all.length > 1 && <h3>{x.reader === "built-in reader" ? "Built-in reader" : x.reader}</h3>}
          <ul className="bars">{rows.map(([k, name]) => { const v = x.heldout.checks[k]; return <li key={k}><span>{name}</span><b>{v.hit} of {v.of}</b><i><i style={{ width: `${(100 * v.hit) / v.of}%` }} /></i></li>; })}</ul>
          <p>{no.hit === 0 ? "It raised no false claims" : `It raised ${no.hit} false claim${no.hit === 1 ? "" : "s"}`} on {no.of} messages where nothing was owed.</p></div>; })}
      </section>}
      <section className="block"><h2>What it covers</h2>
        <p>Failed UPI, IMPS and wallet payments, ATMs that gave no cash, and refunds from online shops. For wrong transfers, card payments, FASTag and payments you didn&apos;t make, it tells you who to contact. It reads English and everyday Hindi.</p></section>
      <section className="block"><h2>Your data</h2>
        <p>If you report a mistake, only the copy you approve is kept, with names and numbers removed. It isn&apos;t linked to you, so it stays after you delete everything.</p>
        <p>Your payments are tied to this browser. They are deleted after 30 days without a visit.</p>
        <button type="button" className="link danger" onClick={() => setAsk(true)}>Delete everything now</button></section>
      <p className="hint">Haq gives general information, not legal advice. A shop&apos;s working-day deadlines are approximate, because holidays differ by state. Haq is an independent project, not connected to any bank or payment app.</p>
      {ask && <Sheet title="Delete everything?" onClose={() => setAsk(false)}>
        <p>All your payments and messages will be removed. This can&apos;t be undone.</p>
        {error && <p className="error" role="alert">{error}</p>}
        <button type="button" className="main bad wide" onClick={async () => { try { await api.wipe(); setAsk(false); await onWiped(); } catch (e) { setError((e as Error).message); } }}>Delete everything</button>
        <button type="button" className="wide" onClick={() => setAsk(false)}>Keep my payments</button></Sheet>}
    </div>
  );
}
