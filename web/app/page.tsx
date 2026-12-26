"use client";
import { useCallback, useEffect, useRef, useState } from "react";
import { flushSync } from "react-dom";
import { About } from "@/components/About";
import { AddScreen } from "@/components/AddScreen";
import { CasePage } from "@/components/CasePage";
import { Back, Home, type Go } from "@/components/Home";
import { Icon } from "@/components/Icon";
import { InsightsView } from "@/components/InsightsView";
import { Sheet } from "@/components/Sheet";
import { api, type Book } from "@/lib/api";

export default function App() {
  const [book, setBook] = useState<Book | null>(null);
  const [error, setError] = useState("");
  const [hash, setHash] = useState("");
  const [add, setAdd] = useState<{ file?: File; manual?: boolean } | null>(null);
  const [menu, setMenu] = useState(false);
  const [starting, setStarting] = useState(false);
  const last = useRef({ band: "", scroll: 0 });

  const load = useCallback(async () => {
    try { setBook(await api.book()); setError(""); } catch (e) { setError((e as Error).message); }
  }, []);
  useEffect(() => {
    load();
    let at = location.hash;
    const read = () => { if (location.hash !== at) window.scrollTo(0, 0); at = location.hash; setHash(at.slice(1)); };
    read();
    addEventListener("popstate", read);
    return () => removeEventListener("popstate", read);
  }, [load]);

  /** Move to a screen. On a phone, the band you tapped grows into the page, and shrinks back when you return. */
  const go: Go = useCallback((to, band) => {
    const home = to === "";
    if (band) last.current = { band, scroll: window.scrollY };
    // An open panel has its own step in the history, so the back button closes it. Reuse that step when leaving from one.
    const url = to ? `#${to}` : location.pathname;
    if (history.state?.panel) history.replaceState(null, "", url); else history.pushState(null, "", url);
    const move = () => {
      flushSync(() => setHash(to));
      window.scrollTo(0, home ? last.current.scroll : 0);
    };
    const el = document.getElementById(`band-${band ?? (home ? last.current.band : "")}`);
    if (!el || !document.startViewTransition || innerWidth >= 900 || matchMedia("(prefers-reduced-motion: reduce)").matches) return move();
    el.style.viewTransitionName = "band";
    document.startViewTransition(move).finished.finally(() => { el.style.viewTransitionName = ""; });
  }, []);
  const back = useCallback(() => go(""), [go]);

  const demo = async (start: boolean) => {
    setStarting(true);
    try { await (start ? api.addSample() : api.removeSample()); if (!start && hash.startsWith("case-")) go(""); await load(); window.scrollTo(0, 0); } catch (e) { setError((e as Error).message); } finally { setStarting(false); }
  };
  const skip = async (days: number) => { try { setBook(await api.clock(days)); setError(""); } catch (e) { setError((e as Error).message); } };

  const cases = book?.cases ?? [];
  const current = hash.startsWith("case-") ? cases.find((c) => c.id === hash.slice(5)) : undefined;
  const screen = current ? "case" : hash === "about" || hash === "insights" || hash === "back" ? hash : "home";
  const item = (name: string, run: () => void) => <li><button type="button" onClick={() => { run(); setMenu(false); }}>{name}</button></li>;

  return (
    <main className={`app ${screen === "home" ? "at-home" : "at-page"}`}>
      <Home book={book} error={error} current={current?.id} go={go} add={(file) => setAdd({ file })} menu={() => setMenu(true)} demo={demo} skip={skip} starting={starting} retry={load} />
      <div className="side">
        {current && book ? <CasePage key={current.id} c={current} today={book.today} onChange={load} onBack={back} />
          : screen === "back" ? <Back cases={cases} go={go} onBack={back} />
            : <div className="paper">{screen !== "home" && <button type="button" className="plain back" aria-label="Back" onClick={back}><Icon name="back" size={28} /></button>}
              {screen === "insights" || (screen === "home" && cases.length > 0) ? <InsightsView book={book} onChange={load} /> : <About onWiped={async () => { go(""); await load(); }} />}</div>}
      </div>
      {add && book && <AddScreen today={book.today} file={add.file} manual={add.manual} onClose={() => setAdd(null)} onSaved={load} open={(id) => { go(`case-${id}`); setAdd(null); }} />}
      {menu && <Sheet title="Haq" onClose={() => setMenu(false)}><ul className="menu">
        {item("Insights", () => go("insights"))}
        {item("How Haq works", () => go("about"))}
        {item("Enter a payment by hand", () => setAdd({ manual: true }))}
        {cases.some((c) => c.sample) ? item("End the demo", () => demo(false)) : item("Load demo payments", () => demo(true))}</ul></Sheet>}
    </main>
  );
}
