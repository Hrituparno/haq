"use client";
import { useEffect, useState } from "react";
import { api, type Accuracy } from "@/lib/api";

const rows: [string, string][] = [["type", "Understood what happened"], ["amount", "Right amount"], ["date", "Right date"], ["promise", "Right refund deadline"], ["scam", "Scams caught"], ["false_claim", "False claims raised"]];

export function Score() {
  const [a, setA] = useState<Accuracy | null>(null);
  useEffect(() => { api.accuracy().then(setA).catch(() => {}); }, []);
  if (!a) return null;
  return (
    <section className="score" aria-labelledby="score-title">
      <h2 id="score-title">How often Haq gets it right</h2>
      <p>Tested on {a.heldout.messages} made-up messages the {a.reader} had never been tuned on. It misses some, so check each case and enter details yourself when it does.</p>
      <table><tbody>{rows.map(([k, label]) => { const v = a.heldout.checks[k]; return v && <tr key={k}><th scope="row">{label}</th><td>{v.hit} of {v.of}</td></tr>; })}</tbody></table>
    </section>
  );
}
