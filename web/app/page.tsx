"use client";
import { useCallback, useEffect, useState } from "react";
import { About } from "@/components/About";
import { AddSheet, type AddMode } from "@/components/AddSheet";
import { CaseView } from "@/components/CaseView";
import { Icon, type IconName } from "@/components/Icon";
import { InsightsView } from "@/components/InsightsView";
import { Row } from "@/components/Row";
import { api, day, money, type Book } from "@/lib/api";
import { needsYou } from "@/lib/cases";

const quick: [AddMode, IconName, string][] = [["message", "message", "Paste message"], ["file", "file", "Upload document"], ["manual", "pen", "Enter details"], ["examples", "play", "Try example"]];
const filters = ["All", "Needs you", "Waiting", "Money back"] as const;

export default function App() {
  const [book, setBook] = useState<Book | null>(null);
  const [error, setError] = useState("");
  const [hash, setHash] = useState("");
  const [add, setAdd] = useState<AddMode | null>(null);
  const [filter, setFilter] = useState<(typeof filters)[number]>("All");

  const load = useCallback(async () => {
    try { setBook(await api.book()); setError(""); } catch (e) { setError((e as Error).message); }
  }, []);
  useEffect(() => {
    load();
    const read = () => { setHash(location.hash.slice(1)); window.scrollTo(0, 0); };
    read();
    addEventListener("hashchange", read);
    return () => removeEventListener("hashchange", read);
  }, [load]);
  const skip = async (days: number) => { try { setBook(await api.clock(days)); setError(""); } catch (e) { setError((e as Error).message); } };

  const [starting, setStarting] = useState(false);
  const demo = async (work: () => Promise<unknown>) => { setStarting(true); try { await work(); await load(); } catch (e) { setError((e as Error).message); } finally { setStarting(false); } };

  const cases = book?.cases ?? [];
  const inDemo = cases.some((c) => c.sample) || !!book?.days_ahead;
  const current = hash.startsWith("case-") ? cases.find((c) => c.id === hash.slice(5)) : undefined;
  const screen = current ? "case" : hash === "about" ? "about" : hash === "insights" ? "insights" : hash === "cases" || hash.startsWith("case-") ? "cases" : "home";
  const owed = cases.filter((c) => !c.refunded_on).reduce((n, c) => n + c.amount_paise, 0);
  const extra = cases.filter((c) => c.status !== "closed").reduce((n, c) => n + c.compensation_paise, 0);
  const urgent = cases.filter(needsYou);
  const others = cases.filter((c) => !needsYou(c));
  const shown = cases.filter((c) => filter === "All" || (filter === "Needs you" ? needsYou(c) : filter === "Money back" ? c.status === "closed" : !needsYou(c) && c.status !== "closed"));
  const nav = (to: string, name: string, icon: IconName, on: boolean) => <a href={`#${to}`} aria-current={on ? "page" : undefined}><Icon name={icon} /><span>{name}</span></a>;

  return (
    <div className={`app on-${screen}`}>
      <nav className="tabs" aria-label="Main">
        {nav("", "Home", "home", screen === "home")}
        {nav("cases", "Cases", "list", screen === "cases" || screen === "case")}
        <button type="button" className="add" onClick={() => setAdd("message")} disabled={!book}><Icon name="plus" size={28} /><span>Add</span></button>
        {nav("insights", "Insights", "chart", screen === "insights")}
        {nav("about", "About", "info", screen === "about")}
      </nav>

      <main>
        <div className="pane list-pane">
          <div className="home">
            <div className="hero">
              <div className="brand"><img src="/icon.svg" alt="" width={34} height={34} /><span>Haq</span>
                {!!book?.days_ahead && <button type="button" className="date" onClick={() => skip(0)}><Icon name="clock" size={16} /> {day(book.today)}, reset</button>}</div>
              {owed > 0 || extra > 0
                ? <><h1>To get back</h1><p className="total">{money(owed)}</p>{extra > 0 && <p className="plus">+ {money(extra)} possible compensation</p>}</>
                : <><h1 className="pitch">Get back the money you&apos;re owed</h1><p className="plus">Failed UPI payments and late refunds, tracked and chased.</p></>}
            </div>
            <div className="quick">{quick.map(([mode, icon, name]) => <button key={mode} type="button" disabled={!book} onClick={() => setAdd(mode)}><span><Icon name={icon} size={26} /></span>{name}</button>)}</div>
            {error && <p className="error block" role="alert">{error} <button type="button" className="link" onClick={load}>Try again</button></p>}
            {!book && !error && <p className="block hint">Opening Haq. The first visit can take a minute while the server wakes up.</p>}
            {inDemo && <div className="block notice"><p><b>You&apos;re in the demo.</b> Cases marked Demo are made up.</p><button type="button" disabled={starting} onClick={() => demo(api.removeSample)}>End demo</button></div>}
            {urgent.length > 0 && <section className="block"><h2>Needs you</h2><ul className="list">{urgent.map((c) => <Row key={c.id} c={c} active={c === current} />)}</ul></section>}
            {others.length > 0 && <section className="block"><h2>{urgent.length ? "Everything else" : "Your cases"}</h2><ul className="list">{others.slice(0, 5).map((c) => <Row key={c.id} c={c} active={c === current} />)}</ul></section>}
            {book && cases.length === 0 && <section className="block empty"><h2>Money goes missing quietly</h2>
              <p>A failed UPI transfer to a person must come back in 1 day. After that, the bank owes you ₹100 a day.</p>
              <button type="button" className="main wide" disabled={starting} onClick={() => demo(api.addSample)}>{starting ? "Loading" : "Explore the demo"}</button>
              <button type="button" className="wide" onClick={() => setAdd("message")}>Check my own message</button></section>}
            {book && inDemo && <section className="block demo"><h2>See what happens next</h2><p>Today is {day(book.today)}. Move the date forward to watch your cases change.</p>
              <div className="chips"><button type="button" disabled={book.days_ahead > 360} onClick={() => skip(book.days_ahead + 5)}>Skip 5 days</button>
                <button type="button" disabled={book.days_ahead > 335} onClick={() => skip(book.days_ahead + 30)}>Skip 30 days</button>
                {book.days_ahead > 0 && <button type="button" onClick={() => skip(0)}>Back to today</button>}</div></section>}
          </div>
          <div className="all">
            <h1>Cases</h1>
            <div className="chips" role="group" aria-label="Show">{filters.map((f) => <button key={f} type="button" aria-pressed={f === filter} onClick={() => setFilter(f)}>{f}</button>)}</div>
            {shown.length ? <ul className="list block">{shown.map((c) => <Row key={c.id} c={c} />)}</ul>
              : <p className="block hint">{!book ? "Opening your cases." : cases.length ? "No cases here." : "No cases yet. Tap Add to check your first message."}</p>}
          </div>
        </div>
        <div className="pane side-pane">
          {current && book ? <CaseView key={current.id} c={current} today={book.today} onChange={load} /> : screen === "about" ? <About onWiped={load} /> : <InsightsView book={book} onChange={load} />}
        </div>
      </main>
      {add && book && <AddSheet start={add} today={book.today} onClose={() => setAdd(null)} onSaved={load} />}
    </div>
  );
}
