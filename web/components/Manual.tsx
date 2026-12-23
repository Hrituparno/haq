"use client";
import { useState } from "react";
import { api } from "@/lib/api";

export function Manual({ today, onAdded, onCancel }: { today: string; onAdded: (id: string) => Promise<void>; onCancel: () => void }) {
  const [kind, setKind] = useState("upi_transfer");
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const shop = kind === "shopping_refund";
  return (
    <form className="manual" onSubmit={async (e) => {
      e.preventDefault();
      const f = Object.fromEntries(new FormData(e.currentTarget)) as Record<string, string>;
      setBusy(true); setError("");
      try {
        const c = await api.manual({ ...f, kind, amount_rupees: Number(f.amount_rupees), promised_by: f.promised_by || null });
        await onAdded(c.id);
      } catch (x) { setError((x as Error).message); setBusy(false); }
    }}>
      <h3>Enter the details</h3>
      <label>What happened
        <select value={kind} onChange={(e) => setKind(e.target.value)}>
          <option value="upi_transfer">UPI to a person failed, money was cut</option>
          <option value="upi_merchant">UPI to a shop failed, money was cut</option>
          <option value="shopping_refund">A shop owes me a refund</option>
        </select>
      </label>
      <label>Amount in rupees<input name="amount_rupees" type="number" min="0.01" step="0.01" inputMode="decimal" required /></label>
      <label>{shop ? "Refund started on" : "Paid on"}<input name="event_date" type="date" max={today} defaultValue={today} required /></label>
      {shop && <label>Promised by (leave empty if no date was given)<input name="promised_by" type="date" /></label>}
      <label>{shop ? "Shop" : "Paid to"}<input name="party" maxLength={120} /></label>
      <label>{shop ? "Order number" : "UPI reference"} (optional)<input name="reference" maxLength={60} /></label>
      {error && <p className="error" role="alert">{error}</p>}
      <div className="actions"><button className="main" disabled={busy}>Add to ledger</button><button type="button" onClick={onCancel}>Cancel</button></div>
    </form>
  );
}
