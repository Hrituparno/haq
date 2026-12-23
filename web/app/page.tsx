"use client";
import { useCallback, useEffect, useState } from "react";
import { Add } from "@/components/Add";
import { Entry } from "@/components/Entry";
import { Score } from "@/components/Score";
import { api, day, money, type Book } from "@/lib/api";

export default function Home() {
  const [book, setBook] = useState<Book | null>(null);
  const [error, setError] = useState("");
  const [openId, setOpenId] = useState("");
  const [sure, setSure] = useState(false);

  const load = useCallback(async (id?: string) => {
    try {
      setBook(await api.book()); setError("");
      if (id) {
        setOpenId(id);
        requestAnimationFrame(() => document.getElementById(`case-${id}`)?.scrollIntoView({ block: "start" }));
      }
    } catch (e) { setError((e as Error).message); }
  }, []);
  useEffect(() => { load(); }, [load]);

  const skip = async (days: number) => { try { setBook(await api.clock(days)); } catch (e) { setError((e as Error).message); } };
  const live = book?.cases.filter((c) => !c.refunded_on) ?? [];
  const owed = live.reduce((n, c) => n + c.amount_paise, 0);
  const extra = book?.cases.filter((c) => c.status !== "closed").reduce((n, c) => n + c.compensation_paise, 0) ?? 0;

  return (
    <>
      <header>
        <p className="name"><span lang="hi">हक़</span> Haq</p>
        <h1>The money you&apos;re owed, written down and chased</h1>
        <p>Failed UPI payments and late refunds slip by. Paste the message and Haq finds the rule, watches the date and prepares your complaint.</p>
      </header>
      <main>
        {book && <Add today={book.today} onChange={load} />}
        <section className="ledger" aria-labelledby="ledger-title">
          <h2 id="ledger-title">Your ledger</h2>
          {error && <p className="error" role="alert">{error} <button type="button" className="link" onClick={() => load()}>Try again</button></p>}
          {!book && !error && <p className="blank">Opening your ledger. The first visit can take a minute while the server wakes up.</p>}
          {book && (book.cases.length === 0
            ? <p className="blank">Nothing written here yet. Add a message, or try an example to see how a case works.</p>
            : <>
              <ul>{book.cases.map((c) => <Entry key={c.id} c={c} today={book.today} open={openId === c.id} toggle={() => setOpenId(openId === c.id ? "" : c.id)} onChange={() => load()} />)}</ul>
              <dl className="total">
                <div><dt>Still to come back</dt><dd>{money(owed)}</dd></div>
                {extra > 0 && <div><dt>Possible compensation</dt><dd>{money(extra)}</dd></div>}
              </dl>
            </>)}
          {book && <div className="clock">
            <p>{book.days_ahead ? <>Demo date: <b>{day(book.today)}</b></> : <>Today is <b>{day(book.today)}</b>. Move the date to see what Haq does later.</>}</p>
            <div className="actions">
              <button type="button" disabled={book.days_ahead + 5 > 365} onClick={() => skip(book.days_ahead + 5)}>Skip 5 days</button>
              <button type="button" disabled={book.days_ahead + 30 > 365} onClick={() => skip(book.days_ahead + 30)}>Skip 30 days</button>
              {book.days_ahead > 0 && <button type="button" className="link" onClick={() => skip(0)}>Back to today</button>}
            </div>
          </div>}
        </section>
        <Score />
      </main>
      <footer>
        <p>Haq gives general information, not legal advice. Working-day deadlines don&apos;t account for bank holidays.</p>
        <p>Your ledger is tied to this browser and is deleted after 30 days without a visit.{" "}
          {sure
            ? <><button type="button" className="link" onClick={async () => { try { await api.wipe(); setSure(false); setOpenId(""); await load(); } catch (e) { setError((e as Error).message); } }}>Yes, delete everything</button>{" "}<button type="button" className="link" onClick={() => setSure(false)}>Keep it</button></>
            : <button type="button" className="link" onClick={() => setSure(true)}>Delete everything now</button>}</p>
      </footer>
    </>
  );
}
