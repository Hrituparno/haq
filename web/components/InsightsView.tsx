"use client";
import { useEffect, useState } from "react";
import { api, money, type Book, type Insights } from "@/lib/api";
import { Icon } from "./Icon";

const periods = [[3, "3 months"], [6, "6 months"], [12, "12 months"]] as const;
const month = (iso: string, long = false) => new Date(`${iso}T00:00:00`).toLocaleDateString("en-GB", long ? { month: "long", year: "numeric" } : { month: "short" });
const pct = (n: number, of: number) => `${of ? (100 * n) / of : 0}%`;

export function InsightsView({ book, onChange }: { book: Book | null; onChange: () => Promise<void> }) {
  const [months, setMonths] = useState(6);
  const [data, setData] = useState<Insights | null>(null);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  useEffect(() => {
    if (!book) return;
    let live = true;
    api.insights(months).then((d) => { if (live) { setData(d); setError(""); } }).catch((e) => { if (live) setError(e.message); });
    return () => { live = false; };
  }, [book, months]);
  const sample = (work: () => Promise<unknown>) => async () => {
    setBusy(true); setError("");
    try { await work(); await onChange(); } catch (e) { setError((e as Error).message); } finally { setBusy(false); }
  };

  const i = data;
  return (
    <div className="insights">
      <h1>Insights</h1>
      {error && <p className="error block" role="alert">{error}</p>}
      {!i && !error && <p className="block hint">Working out your numbers.</p>}
      {i && i.has_sample && <div className="block notice"><p><b>Sample data is included.</b> These cases are made up so you can explore.</p>
        <button type="button" disabled={busy} onClick={sample(api.removeSample)}>Remove sample data</button></div>}
      {i && i.cases === 0 && i.agent.messages === 0
        ? <section className="block empty"><h2>Nothing to measure yet</h2>
          <p>Once you add cases, you&apos;ll see what came back, who keeps you waiting and what you can still claim.</p>
          <button type="button" className="main" disabled={busy} onClick={sample(api.addSample)}>{busy ? "Loading" : "Load sample data"}</button></section>
        : i && <>
          <div className="chips" role="group" aria-label="Period">{periods.map(([n, name]) => <button key={n} type="button" aria-pressed={n === months} onClick={() => setMonths(n)}>{name}</button>)}</div>
          <Money i={i} />
          {i.notes.length > 0 && <section className="block"><h2>Worth knowing</h2><ul className="notes">{i.notes.map((n) => <li key={n}>{n}</li>)}</ul></section>}
          {i.cases > 0 && <Months i={i} />}
          {i.stages.length > 0 && <Bars title="Where the rest is stuck" rows={i.stages.map((s) => ({ key: s.key, name: s.name, note: count(s.cases, "case"), value: s.amount, show: money(s.amount) }))} />}
          {i.waits.some((w) => w.late > 0) && <Bars title="Who keeps you waiting" sub="Average days past the deadline. Cases still open count up to today."
            rows={i.waits.map((w) => ({ key: w.name, name: w.name, note: count(w.cases, "case") + (w.open ? `, ${w.open} still open` : ""), value: w.late, show: w.late ? `${w.late} days` : "On time" }))} />}
          {i.agent.messages > 0 && <Agent i={i} />}
        </>}
    </div>
  );
}

const count = (n: number, word: string) => `${n} ${word}${n === 1 ? "" : "s"}`;

function Money({ i }: { i: Insights }) {
  const all = i.back + i.out;
  return (
    <section className="block"><h2>Money back</h2>
      {all === 0 ? <p>No cases in this period.</p> : <>
        <p className="headline">{money(i.back)} <span>of {money(all)}</span></p>
        <div className="share" aria-hidden="true">{i.back > 0 && <i className="c-back" style={{ flexGrow: i.back }} />}{i.out > 0 && <i className="c-out" style={{ flexGrow: i.out }} />}</div>
        <dl className="facts">
          <div><dt>Still out</dt><dd>{money(i.out)}</dd></div>
          {i.on_time_of > 0 && <div><dt>Came back on time</dt><dd>{i.on_time} of {i.on_time_of}</dd></div>}
          {i.days_to_return !== null && <div><dt>Average wait</dt><dd>{i.days_to_return} days</dd></div>}
          {(i.compensation_possible > 0 || i.compensation_received > 0) && <div><dt>Compensation</dt><dd>{money(i.compensation_received)} received{i.compensation_possible > 0 && <>, {money(i.compensation_possible)} possible</>}</dd></div>}
        </dl></>}
    </section>
  );
}

function Months({ i }: { i: Insights }) {
  const [on, setOn] = useState<number | null>(null);
  const most = Math.max(...i.by_month.map((m) => m.back + m.out), 1);
  const step = [1, 2, 2.5, 5, 10].map((s) => s * 10 ** Math.floor(Math.log10(most / 2))).find((s) => s * 2 >= most) ?? most;
  const max = step * 2;
  const at = on === null ? null : i.by_month[on];
  return (
    <section className="block"><h2>Month by month</h2>
      <p className="hint">By the month the payment or refund started</p>
      <p className="legend"><span><i className="c-back" />Came back</span><span><i className="c-out" />Still out</span></p>
      <div className="plot" onMouseLeave={() => setOn(null)}>
        {[2, 1, 0].map((n) => <span key={n} className="grid" style={{ bottom: `${n * 50}%` }}><em>{money(n * step)}</em></span>)}
        <div className="cols">{i.by_month.map((m, n) => (
          <button key={m.month} type="button" className="col" aria-label={`${month(m.month, true)}: ${money(m.back)} came back, ${money(m.out)} still out`}
            aria-pressed={on === n} onMouseEnter={() => setOn(n)} onFocus={() => setOn(n)} onBlur={() => setOn(null)} onClick={() => setOn(n)}>
            <span className="stack">{m.out > 0 && <i className="c-out" style={{ height: pct(m.out, max) }} />}{m.back > 0 && <i className="c-back" style={{ height: pct(m.back, max) }} />}</span>
          </button>))}</div>
      </div>
      <div className="months" aria-hidden="true">{i.by_month.map((m) => <span key={m.month}>{month(m.month)}</span>)}</div>
      <p className="readout" aria-live="polite">{at ? <><b>{month(at.month, true)}</b> {money(at.back)} came back, {money(at.out)} still out</> : "Tap a month to see its numbers."}</p>
      <details><summary>See as a table</summary><table><thead><tr><th scope="col">Month</th><th scope="col">Came back</th><th scope="col">Still out</th></tr></thead>
        <tbody>{i.by_month.map((m) => <tr key={m.month}><th scope="row">{month(m.month, true)}</th><td>{money(m.back)}</td><td>{money(m.out)}</td></tr>)}</tbody></table></details>
    </section>
  );
}

type BarRow = { key: string; name: string; note?: string; value: number; show: string };
function Bars({ title, sub, rows, children }: { title: string; sub?: string; rows: BarRow[]; children?: React.ReactNode }) {
  const max = Math.max(...rows.map((r) => r.value), 1);
  return (
    <section className="block"><h2>{title}</h2>{sub && <p className="hint">{sub}</p>}
      <ul className="hbars">{rows.map((r) => <li key={r.key}><span>{r.name}{r.note && <small>{r.note}</small>}</span><b>{r.show}</b>
        <i className="track" aria-hidden="true"><i style={{ width: pct(r.value, max) }} /></i></li>)}</ul>{children}</section>
  );
}

function Agent({ i }: { i: Insights }) {
  const a = i.agent;
  const facts = [
    a.dropped > 0 && `Dropped facts it couldn't find in the message ${count(a.dropped, "time")}.`,
    a.blocked > 0 && `The guard stopped an unexpected step ${count(a.blocked, "time")}.`,
  ].filter(Boolean) as string[];
  return (
    <Bars title="What the agent did" sub={`${count(a.messages, "message")} checked${a.readers.length ? ` with the ${a.readers.join(" and ")}` : ""}. Haq counts these without keeping messages it turned away.`}
      rows={a.outcomes.map((o) => ({ key: o.key, name: o.name, value: o.count, show: String(o.count) }))}>
      {facts.length > 0 && <ul className="notes">{facts.map((f) => <li key={f}>{f}</li>)}</ul>}
      <p><a className="more" href="#about">See how accurate it is <Icon name="info" size={18} /></a></p>
    </Bars>
  );
}
