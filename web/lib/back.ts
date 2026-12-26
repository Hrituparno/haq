"use client";
import { useEffect, useRef } from "react";

const panels: number[] = [];
let next = 1;

/** Makes the phone's back button close the panel on top, instead of leaving the page. */
export function useBack(close: () => void) {
  const latest = useRef(close);
  useEffect(() => { latest.current = close; });
  useEffect(() => {
    const id = next++;
    panels.push(id);
    // One panel opening as another closes takes over its step
    const left = history.state?.panel;
    if (left && !panels.slice(0, -1).includes(left)) history.replaceState({ panel: id }, ""); else history.pushState({ panel: id }, "");
    const back = () => { if (panels.at(-1) === id && history.state?.panel !== id) latest.current(); };
    addEventListener("popstate", back);
    return () => {
      removeEventListener("popstate", back);
      panels.splice(panels.indexOf(id), 1);
      setTimeout(() => { if (history.state?.panel === id) history.back(); });  // closed by a button: remove our step
    };
  }, []);
}
