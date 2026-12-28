import { useCallback, useEffect, useState } from "react";

/** `#/people/aria-chen` becomes ["people", "aria-chen"]. Pairing links (`#fs-pair=`) are left alone. */
function read(): string[] | null {
  const h = window.location.hash;
  if (!h.startsWith("#/")) return null;
  const parts = h.slice(2).split("/").filter(Boolean).map((x) => { try { return decodeURIComponent(x); } catch { return x; } });
  return parts.length ? parts : null;
}

/** Older links such as `?tab=finance` open that detailed panel straight away. */
export function useRoute(startInDetail: boolean): [string[], (path: string, search?: string) => void] {
  const home = startInDetail ? "detail" : "today";
  const [route, setRoute] = useState<string[]>(() => read() ?? [home]);
  useEffect(() => {
    const on = () => setRoute(read() ?? [home]);
    // Going back out of a detailed panel changes the query too, and then only popstate fires.
    window.addEventListener("hashchange", on);
    window.addEventListener("popstate", on);
    return () => {
      window.removeEventListener("hashchange", on);
      window.removeEventListener("popstate", on);
    };
  }, [home]);
  const go = useCallback((path: string, search?: string) => {
    if (search !== undefined) {
      // A detailed panel keeps its own place in the query string. Both must change in one step,
      // or App reads the old query when the address changes and opens the wrong panel.
      window.history.pushState(null, "", `${window.location.pathname}${search}#/${path}`);
      setRoute(read() ?? [home]);
      return;
    }
    if (window.location.hash !== `#/${path}`) window.location.hash = `#/${path}`;
  }, [home]);
  return [route, go];
}
