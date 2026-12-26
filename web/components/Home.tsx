"use client";
import { money, type Book, type Case } from "@/lib/api";
import { label, look, stillOwed, title } from "@/lib/cases";
import { Icon } from "./Icon";

export type Go = (to: string, band?: string) => void;
const order = { red: 0, yellow: 1, blue: 2, green: 3 };

export function Home({ book, error, current, go, add, menu, demo, skip, starting, retry }: {
  book: Book | null; error: string; current?: string; go: Go; add: (file?: File) => void; menu: () => void;
  demo: (start: boolean) => void; skip: (days: number) => void; starting: boolean; retry: () => void;
}) {
  const cases = book?.cases ?? [];
  const open = cases.filter((c) => c.status !== "closed").sort((a, b) => order[look(a)] - order[look(b)] || stillOwed(b) - stillOwed(a));
  const back = cases.reduce((n, c) => n + c.back_paise, 0);
  const total = open.reduce((n, c) => n + (c.unconfirmed ? 0 : stillOwed(c)), 0);
  const most = Math.max(...open.map(stillOwed), 1);
  const inDemo = cases.some((c) => c.sample) || !!book?.days_ahead;

  return (
    <div className="home">
      <header className="top">
        {cases.length > 0 ? <div><p>You may be owed</p><h1 className={money(total).length > 8 ? "long" : undefined}>{money(total)}</h1></div> : <h1 className="logo">Haq</h1>}
        <button type="button" className="plain" aria-label="Menu" onClick={menu}><Icon name="menu" size={30} /></button>
      </header>
      {error && <p className="strip" role="alert">{error} <button type="button" onClick={retry}>Try again</button></p>}
      {book && inDemo && <div className="strip"><p>Demo, {new Date(`${book.today}T00:00:00`).toLocaleDateString("en-GB", { day: "numeric", month: "short" })}</p>
        <button type="button" disabled={book.days_ahead > 360} onClick={() => skip(book.days_ahead + 5)}>+5 days</button>
        <button type="button" disabled={book.days_ahead > 335} onClick={() => skip(book.days_ahead + 30)}>+30 days</button>
        <button type="button" disabled={starting} onClick={() => demo(false)}>End</button></div>}
      <section className="bands" aria-label="Payments">
        {!book && !error && <div className="band blue solo"><p className="say">Waking up. The first visit can take a minute.</p></div>}
        {book && cases.length === 0 && <>
          <div className="band red hero"><p className="say">A failed payment that comes back late can earn you</p>
            <p className="hero-sum">₹100 <span>a day</span></p>
            <ul className="coins" aria-hidden="true">{[0, 1, 2, 3].map((i) => <li key={i} style={{ animationDelay: `${300 + i * 160}ms` }}><b>₹100</b></li>)}<li className="soon" style={{ animationDelay: "940ms" }}><b>+100</b></li></ul></div>
          <div className="band blue"><p className="say small">Haq finds the rule, watches the date and writes the complaint. You send it.</p></div>
          <button type="button" className="band yellow row" disabled={starting} onClick={() => demo(true)}><b>{starting ? "Loading the demo" : "See it with demo payments"}</b><Icon name="play" size={28} /></button>
        </>}
        {open.map((c, i) => <Band key={c.id} c={c} deep={open.slice(0, i).filter((x) => look(x) === look(c)).length % 2 === 1} today={book!.today} share={stillOwed(c) / most} active={c.id === current} go={go} />)}
        {cases.length > 0 && open.length === 0 && <div className="band green solo"><p className="say">Nothing left to chase.</p></div>}
        {back > 0 && <a id="band-back" className="band green row" href="#back" onClick={(e) => { e.preventDefault(); go("back", "back"); }}><b>Back with you</b><span className="sum">{money(back)}</span></a>}
      </section>
      <Composer add={add} disabled={!book} />
    </div>
  );
}

function Band({ c, deep, today, share, active, go }: { c: Case; deep: boolean; today: string; share: number; active: boolean; go: Go }) {
  const q = c.status === "needs_info" || c.unconfirmed;
  const size = q ? 0 : Math.sqrt(share);
  const cta = look(c) === "blue" ? undefined : { overdue: "Complain", no_date: "Ask", escalate: "Go higher", compensation: "Claim" }[c.status as string];
  return (
    <a id={`band-${c.id}`} href={`#case-${c.id}`} className={`band ${look(c)}${size < 0.45 ? " row" : ""}${deep ? " deep" : ""}`} aria-current={active || undefined}
      style={{ flex: `${Math.round(6 + size * 20)} 0 auto`, minHeight: Math.round(76 + size * 92) }} onClick={(e) => { e.preventDefault(); go(`case-${c.id}`, c.id); }}>
      <span className="band-head"><b>{c.question === "payee" ? "Person or shop?" : title(c)}</b><span>{c.sample && <span className="sr">Demo, </span>}{label(c, today)}</span></span>
      <span className="band-foot"><span className="sum" style={{ fontSize: Math.round((38 + size * 34) * (money(stillOwed(c)).length > 8 ? 0.72 : 1)) }}>{q && !c.amount ? "₹ ?" : money(stillOwed(c))}</span>
        {cta && size >= 0.45 && <span className="cta">{cta}</span>}</span>
    </a>
  );
}

export function Composer({ add, disabled }: { add: (file?: File) => void; disabled: boolean }) {
  return (
    <div className="composer">
      <button type="button" className="paste" disabled={disabled} onClick={() => add()}>Paste a bank message</button>
      <label className={`snap${disabled ? " off" : ""}`}><Icon name="camera" size={27} /><span className="sr">Add a photo or document</span>
        <input type="file" disabled={disabled} accept=".pdf,.docx,.eml,.txt,.html,image/*,application/pdf,text/plain,message/rfc822" onChange={(e) => { const f = e.target.files?.[0]; e.target.value = ""; if (f) add(f); }} /></label>
    </div>
  );
}

export function Back({ cases, go, onBack }: { cases: Case[]; go: Go; onBack: () => void }) {
  const done = cases.filter((c) => c.back_paise > 0);
  return (
    <article className="page green">
      <div className="page-top"><button type="button" className="plain back" aria-label="Back" onClick={onBack}><Icon name="back" size={28} /></button></div>
      <header><h1>Back with you</h1><p className="giant">{money(done.reduce((n, c) => n + c.back_paise, 0))}</p></header>
      <ul className="returned">{done.map((c) => <li key={c.id}><a href={`#case-${c.id}`} onClick={(e) => { e.preventDefault(); go(`case-${c.id}`); }}>
        <span><b>{title(c)}</b><span>{c.left_paise > 0 ? `${money(c.left_paise)} still due` : c.days_late ? `${c.days_late} day${c.days_late === 1 ? "" : "s"} late` : "On time"}</span></span><b className="sum">{money(c.back_paise)}</b></a></li>)}</ul>
    </article>
  );
}
