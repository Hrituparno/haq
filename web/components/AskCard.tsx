"use client";
import { useState } from "react";
import { day, money, type Answers, type Ask, type Option, type Outcome } from "@/lib/api";
import { stillOwed, title } from "@/lib/cases";

type Choice = [label: string, value: string];
const simple: Partial<Record<Ask, { q: string; why: string; choices: Choice[] }>> = {
  trouble: { q: "What went wrong?", why: "I can see money moved, but not what happened next.", choices: [["It failed, but I was charged", "failed"], ["A refund hasn't come", "refund"], ["Nothing's wrong", "fine"]] },
  debited: { q: "Did money leave your account?", why: "The message says the payment failed, but not whether you were charged.", choices: [["Yes", "yes"], ["No", "no"], ["Not sure", "unsure"]] },
  whose: { q: "Whose account was it?", why: "Only the person who was charged can complain to the bank.", choices: [["Mine", "mine"], ["Someone else's", "theirs"]] },
  store_credit: { q: "Did you agree to store credit?", why: "The shop gave this refund as credit, not money.", choices: [["Yes, that's fine", "yes"], ["No, I want money", "no"]] },
  rejected: { q: "Do you want to complain?", why: "The shop rejected this refund. I can write to its grievance officer and ask it to look again.", choices: [["Yes, write it", "yes"], ["No, leave it", "no"]] },
};

/** One question to settle before anything is saved. */
export function AskCard({ r, ask, today, busy, error, reply }: { r: Outcome; ask: Ask; today: string; busy: boolean; error: string; reply: (a: Answers) => void }) {
  const refs = ask === "twice" ? (r.options as string[]) : [];
  const [value, setValue] = useState(ask === "twice" ? refs[1] ?? "" : "");
  const several = ask === "which" ? (r.options as Option[]) : [];
  const [picked, setPicked] = useState(several.map((_, i) => i));
  const s = simple[ask];
  const oops = error && <p className="error" role="alert">{error}</p>;

  if (s) return <div className="reply yellow"><h3 tabIndex={-1}>{s.q}</h3><p>{s.why}</p>{oops}
    <div className={s.choices.length === 2 ? "pick" : "stack-buttons"}>{s.choices.map(([name, v]) => <button key={v} type="button" disabled={busy} onClick={() => reply({ [ask]: v })}>{name}</button>)}</div></div>;

  if (ask === "which") return <form className="reply yellow" onSubmit={(e) => { e.preventDefault(); reply({ which: picked }); }}>
    <h3 tabIndex={-1}>Which should I track?</h3><p>I found {several.length} failed payments in this message.</p>
    <ul className="ticks">{several.map((o, i) => <li key={i}><label><input type="checkbox" checked={picked.includes(i)} onChange={(e) => setPicked(e.target.checked ? [...picked, i] : picked.filter((x) => x !== i))} />
      <span><b>{o.party ?? "Payment"}</b>{o.date && <span>{day(o.date)}</span>}</span><b className="sum">{o.amount}</b></label></li>)}</ul>{oops}
    <button className="main" disabled={busy || !picked.length}>Track {picked.length === several.length ? "all" : picked.length || "none"}</button></form>;

  if (ask === "same" && r.match) return <div className="reply yellow"><h3 tabIndex={-1}>Is this the same payment?</h3>
    <p>You already have {title(r.match)}, {money(stillOwed(r.match) || r.match.amount_paise)}, from {day(r.match.event_date)}.</p>{oops}
    <div className="pick"><button type="button" disabled={busy} onClick={() => reply({ same: "yes" })}>Same one</button><button type="button" disabled={busy} onClick={() => reply({ same: "no" })}>A different one</button></div></div>;

  const date = ask === "paid_on";
  return <form className="reply yellow" onSubmit={(e) => { e.preventDefault(); reply({ [ask]: value.trim() }); }}>
    <h3 tabIndex={-1}>{date ? "When did you pay?" : "Which payment is the extra one?"}</h3>
    <p>{date ? "The message has no date I can use, and the deadline depends on it." : "Your bank statement shows a reference number for each payment. Give me the second one."}</p>
    <label>{date ? "Date" : "Reference number"}<input type={date ? "date" : "text"} value={value} max={date ? today : undefined} maxLength={date ? undefined : 60} minLength={date ? undefined : 4} onChange={(e) => setValue(e.target.value)} required /></label>
    {!date && <p>If the shop did receive both payments, the shop has to refund you, not the bank.</p>}{oops}
    <button className="main" disabled={busy}>Continue</button></form>;
}
