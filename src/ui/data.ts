import { useEffect, useState } from "preact/hooks";
import type { ShowsFile } from "../lib/shows";
import { loadShows, loadCatalog, loadHistory, loadTip, type ItemTip, loadVariants, type VariantRow, loadIndexes, loadIndexMeta, loadMeta, loadQuotes, loadRecap, loadRecapList, loadWeekly, type IndexMeta, type IndexSeries, type CatalogItem, type ItemHistory, type Meta } from "../data/live";
import type { Quote } from "../lib/quotes";
import type { Lang } from "../lib/i18n";
import type { RecapFile, RecapKind, RecapList, WeeklyRecap } from "../lib/weekly";
import { parseRecipes, type RecipeBook, type RecipeRow } from "../lib/crafting";

export interface Async<T> {
  data: T | null;
  error: string | null;
  loading: boolean;
}

/**
 * Run an async loader when `key` changes. Keys may end in ":<refresh version>"; a refresh of the same thing keeps
 * showing the old data while it reloads, but switching to something else (another item or house) starts empty, so a
 * failed load never shows the previous item's data.
 */
export function useAsync<T>(load: () => Promise<T>, key: string): Async<T> {
  const [state, setState] = useState<Async<T> & { id?: string }>({ data: null, error: null, loading: true });
  const id = key.replace(/:\d+$/, "");
  useEffect(() => {
    let alive = true;
    setState((s) => ({ data: s.id === id ? s.data : null, error: null, loading: true, id }));
    load().then(
      (data) => alive && setState({ data, error: null, loading: false, id }),
      (error: unknown) => alive && setState((s) => ({ data: s.data, error: error instanceof Error ? error.message : String(error), loading: false, id })),
    );
    return () => {
      alive = false;
    };
  }, [key]);
  return state;
}

let refreshVersion = 0;
const refreshListeners = new Set<() => void>();
/** Bump the data version: every hook reloads (files are re-fetched when older than 10 minutes). */
export function bumpRefresh(): void {
  refreshVersion++;
  refreshListeners.forEach((fn) => fn());
}
export function useRefreshVersion(): number {
  const [v, setV] = useState(refreshVersion);
  useEffect(() => {
    const fn = () => setV(refreshVersion);
    refreshListeners.add(fn);
    return () => refreshListeners.delete(fn);
  }, []);
  return v;
}

export function useMeta(): Async<Meta> {
  const v = useRefreshVersion();
  return useAsync(() => loadMeta(), `meta:${v}`);
}

export function useCatalog(): Async<Map<number, CatalogItem>> {
  return useAsync(() => loadCatalog(), "catalog");
}

export function useQuotes(house: number): Async<Map<number, Quote>> {
  const v = useRefreshVersion();
  return useAsync(() => loadQuotes(house), `quotes:${house}:${v}`);
}

export function useHistory(house: number, itemId: number | null): Async<ItemHistory> {
  const v = useRefreshVersion();
  return useAsync(() => (itemId == null ? Promise.resolve({ hourly: [], daily: [] }) : loadHistory(house, itemId)), `history:${house}:${itemId}:${v}`);
}

export function useIndexMeta(): Async<IndexMeta> {
  return useAsync(() => loadIndexMeta(), "indexmeta:0");
}
export function useIndexes(house: number): Async<Record<string, IndexSeries>> {
  const v = useRefreshVersion();
  return useAsync(() => loadIndexes(house), `indexes:${house}:${v}`);
}

export function useWeekly(house: number): Async<WeeklyRecap | null> {
  const v = useRefreshVersion();
  return useAsync(() => loadWeekly(house), `weekly:${house}:${v}`);
}

export function useRecapList(house: number): Async<RecapList | null> {
  const v = useRefreshVersion();
  return useAsync(() => loadRecapList(house), `recaplist:${house}:${v}`);
}

export function useRecap(house: number, kind: RecapKind, key: string | null): Async<RecapFile | null> {
  return useAsync(() => (key ? loadRecap(house, kind, key) : Promise.resolve(null)), `recap:${house}:${kind}:${key}`);
}

let recipesPromise: Promise<RecipeBook> | null = null;
/** WoW Forever recipes (shipped with the app, loaded on first use). */
export function useRecipes(): Async<RecipeBook> {
  recipesPromise ??= import("../data/recipes.json?raw").then((m) => parseRecipes(JSON.parse(m.default) as { recipes: RecipeRow[]; vendor: Record<string, number> }));
  recipesPromise.catch(() => (recipesPromise = null));
  return useAsync(() => recipesPromise!, "recipes");
}

/** Price histories of several items in one house (e.g. a recipe's reagents). */
export function useHistories(house: number, ids: readonly number[]): Async<Map<number, ItemHistory>> {
  const v = useRefreshVersion();
  return useAsync(
    () => Promise.all(ids.map((id) => loadHistory(house, id).then((h) => [id, h] as const, () => [id, { hourly: [], daily: [] } as ItemHistory] as const))).then((rows) => new Map(rows)),
    `histories:${house}:${ids.join(",")}:${v}`,
  );
}

export function useVariants(house: number): Async<{ t: number; items: Map<number, VariantRow[]> }> {
  const v = useRefreshVersion();
  return useAsync(() => loadVariants(house), `variants:${house}:${v}`);
}

/** One item's tooltip and vendor prices (tip/ files, 1.6); null while the collector has not read it yet. */
export function useTip(itemId: number, lang: Lang): Async<ItemTip | null> {
  return useAsync(() => loadTip(itemId, lang), `tip:${itemId}:${lang}`);
}

/** The Shows tab's episodes (and whether they come from the offline copy); reloads with every refresh. */
export function useShows(): Async<{ file: ShowsFile; offline: boolean }> {
  const v = useRefreshVersion();
  return useAsync(() => loadShows(), `shows:${v}`);
}
