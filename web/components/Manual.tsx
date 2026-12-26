"use client";
import { useState } from "react";
import { api, type Case } from "@/lib/api";

/** Adds a case by hand, or corrects one when `c` is given. */
export function Manual({ today, onAdded, c }: { today: string; onAdded: (id: string) => Promise<void>; c?: Case }) {
  const [kind, setKind] = useState(!c || c.kind === "upi_unknown" ? "upi_transfer" : c.kind);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const shop = kind === "shopping_refund";
  return (
    <form onSubmit={async (e) => {
      e.preventDefault();
      const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>;
      setBusy(true); setError("");
      try {
        const body = { ...f, kind, amount_rupees: Number(f.amount_rupees), promised_by: f.promised_by || null };
        await onAdded((c ? await api.correct(c.id, body) : await api.manual(body)).id);
      } catch (x) { setError((x as Error).message); setBusy(false); }
    }}>
      <label>What happened
        <select value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="upi_transfer">UPI to a person failed, money was cut</option>
          <option value="upi_merchant">UPI to a shop failed, money was cut</option>
          <option value="imps_transfer">IMPS transfer failed, money was cut</option>
          <option value="atm_cash">ATM gave no cash, money was cut</option>
          <option value="wallet_payment">Wallet payment failed, money was cut</option>
          <option value="shopping_refund">A shop owes me a refund</option>
        </select>
      </label>
      <label>Amount in rupees<input name="amount_rupees" type="number" min="0.01" step="0.01" inputMode="decimal" defaultValue={c?.amount_paise ? c.amount_paise / 100 : undefined} required /></label>
      <label>{shop ? "Refund started on" : "Paid on"}<input name="event_date" type="date" max={today} defaultValue={c?.event_date ?? today} required /></label>
      {shop && <label>Promised by (leave empty if no date was given)<input name="promised_by" type="date" defaultValue={c?.due ?? undefined} /></label>}
      {kind !== "atm_cash" && <label>{shop ? "Shop" : "Paid to"}<input name="party" maxLength={120} defaultValue={c?.party ?? ""} /></label>}
      <label>{shop ? "Order number" : "Reference number"} (optional)<input name="reference" maxLength={60} defaultValue={c?.reference ?? ""} /></label>
      {error && <p className="error" role="alert">{error}</p>}
      <button className="main wide" disabled={busy}>{c ? "Save details" : "Add payment"}</button>
    </form>
  );
}
