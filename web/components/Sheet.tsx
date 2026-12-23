"use client";
import { useEffect, useRef } from "react";
import { Icon } from "./Icon";

/** A panel that slides up on a phone and opens in the centre on a wide screen. */
export function Sheet({ title, onClose, children }: { title: string; onClose: () => void; children: React.ReactNode }) {
  const ref = useRef<HTMLDialogElement>(null);
  useEffect(() => { const d = ref.current; if (d && !d.open) d.showModal(); return () => d?.close(); }, []);
  return (
    <dialog ref={ref} className="sheet" aria-label={title} onCancel={(e) => { e.preventDefault(); onClose(); }} onClick={(e) => { if (e.target === ref.current) onClose(); }}>
      <div className="sheet-in">
        <div className="sheet-top"><h2>{title}</h2><button type="button" className="round" aria-label="Close" onClick={onClose}><Icon name="close" /></button></div>
        {children}
      </div>
    </dialog>
  );
}
