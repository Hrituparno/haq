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
  const f = a?.heldout.checks.false_claim;
  return (
    <div className="about">
      <h1>About Haq</h1>
      <section className="block"><h2>How it works</h2>
        <ol className="how">
          <li><b>Checks for scams</b><span>Risky messages stop here and are not saved.</span></li>
          <li><b>Reads the message</b><span>Any fact that isn&apos;t in the message is dropped.</span></li>
          <li><b>Finds the rule</b><span>Deadlines and amounts are calculated in code from official rules, never guessed.</span></li>
          <li><b>Watches the date</b><span>When the money is late, your complaint is ready. You send it.</span></li>
        </ol></section>
      {a && f && <section className="block"><h2>How often it&apos;s right</h2>
        <p>Tested on {a.heldout.messages} made-up messages the {a.reader} was never tuned on. It misses some, so check each case.</p>
        <ul className="bars">{rows.map(([k, name]) => { const v = a.heldout.checks[k]; return <li key={k}><span>{name}</span><b>{v.hit} of {v.of}</b><i><i style={{ width: `${(100 * v.hit) / v.of}%` }} /></i></li>; })}</ul>
        <p>{f.hit === 0 ? `It raised no false claims on ${f.of} messages where nothing was owed.` : `It raised ${f.hit} false claims on ${f.of} messages where nothing was owed.`}</p>
      </section>}
      <section className="block"><h2>Your data</h2>
        <p>Your cases are tied to this browser. They are deleted after 30 days without a visit.</p>
        <button type="button" className="link danger" onClick={() => setAsk(true)}>Delete everything now</button></section>
      <p className="hint">Haq gives general information, not legal advice. Working-day deadlines don&apos;t account for bank holidays. Haq is an independent project, not connected to any bank or payment app.</p>
      {ask && <Sheet title="Delete everything?" onClose={() => setAsk(false)}>
        <p>All your cases and messages will be removed. This can&apos;t be undone.</p>
        {error && <p className="error" role="alert">{error}</p>}
        <button type="button" className="main bad wide" onClick={async () => { try { await api.wipe(); setAsk(false); await onWiped(); location.hash = ""; } catch (e) { setError((e as Error).message); } }}>Delete everything</button>
        <button type="button" className="wide" onClick={() => setAsk(false)}>Keep my cases</button></Sheet>}
    </div>
  );
}
