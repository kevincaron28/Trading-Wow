import type { ComponentType } from "preact";
import { useEffect, useState } from "preact/hooks";
import { t } from "../lib/i18n";
import { useStore } from "../app/store";
import { ErrorMsg, Loading } from "./parts";

/**
 * A screen loaded on first use: keeps the chart library (Lightweight Charts) out of the first download, so the
 * Market tab shows sooner. `preload` warms it in the background once the app has started.
 */
export function lazyScreen<P extends object>(load: () => Promise<ComponentType<P>>): ComponentType<P> & { preload: () => Promise<void> } {
  let loaded: ComponentType<P> | null = null;
  let pending: Promise<void> | null = null;
  const preload = (): Promise<void> =>
    (pending ??= load().then(
      (c) => { loaded = c; },
      (e: unknown) => { pending = null; throw e; },
    ));
  function Lazy(props: P) {
    const s = useStore();
    const [, setReady] = useState(0);
    const [failed, setFailed] = useState(false);
    useEffect(() => {
      if (loaded || failed) return;
      let live = true;
      preload().then(() => live && setReady(1), () => live && setFailed(true));
      return () => { live = false; };
    }, [failed]);
    const Screen = loaded;
    if (Screen) return <Screen {...props} />;
    if (failed) return <ErrorMsg text={t(s.lang, "loadError")} retry={() => setFailed(false)} retryLabel={t(s.lang, "retry")} />;
    return <Loading text={t(s.lang, "loading")} />;
  }
  return Object.assign(Lazy, { preload });
}
