"use client";
import { useState } from "react";
import { api } from "@/lib/api";
import { Sheet } from "./Sheet";

const problems = [["missed", "It missed money I'm owed"], ["wrong_facts", "It got the amount, name or date wrong"], ["wrong_type", "It misunderstood what happened"], ["other", "Something else"]];

/** Lets someone send a message Haq got wrong. They see and can edit the cleaned copy before it leaves. */
export function Report({ text, outcome }: { text: string; outcome: string }) {
  const [open, setOpen] = useState(false);
  const [clean, setClean] = useState("");
  const [problem, setProblem] = useState(problems[0][0]);
  const [state, setState] = useState<"" | "busy" | "sent">("");
  const [error, setError] = useState("");
  const start = async () => { setError(""); setState("busy"); try { setClean((await api.clean(text)).text); setOpen(true); } catch (e) { setError((e as Error).message); } setState(""); };
  if (state === "sent") return <p className="hint report" role="status">Sent. Thank you, this helps me fix it.</p>;
  return <>
    <button type="button" className="link report" disabled={state === "busy"} onClick={start}>Haq got this wrong</button>
    {error && !open && <p className="error" role="alert">{error}</p>}
    {open && <Sheet title="Report a mistake" onClose={() => setOpen(false)}>
      <form onSubmit={async (e) => { e.preventDefault(); setState("busy"); try { await api.report(clean, outcome, problem); setOpen(false); setState("sent"); } catch (x) { setError((x as Error).message); setState(""); } }}>
        <label>What went wrong?<select value={problem} onChange={(e) => setProblem(e.target.value)}>{problems.map(([v, n]) => <option key={v} value={v}>{n}</option>)}</select></label>
        <label>This is what will be sent. Remove any name I missed<textarea rows={6} minLength={5} maxLength={4000} value={clean} onChange={(e) => setClean(e.target.value)} required /></label>
        <p className="hint">Names and numbers are taken out. The copy is kept to fix Haq, and isn&apos;t linked to you.</p>
        {error && <p className="error" role="alert">{error}</p>}
        <button className="main wide" disabled={state === "busy"}>Send this copy</button>
        <button type="button" className="wide" onClick={() => setOpen(false)}>Don&apos;t send</button></form></Sheet>}
  </>;
}
