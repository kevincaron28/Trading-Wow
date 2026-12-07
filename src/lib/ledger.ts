/**
 * "My trading": the player's own Guilded Market ledger, sent by the Guilded companion to the Guilded bot, read here with
 * the private key from Discord's /craft market ledger (a link ?ledger=KEY). Amounts are copper; times are Unix seconds.
 * The bot keeps a summary only: per item what was bought and sold in the last 90 days and the profit (after the
 * house's 5% cut, cost at the average buy price), the newest sales and buys, and the total gold per day.
 */
export const LEDGER_API = "https://guilded.kcaron.top/api/v1/goldcandle/ledger";

export interface LedgerItem { i: number; n?: string; bq: number; bc: number; sq: number; sn: number; profit: number; cost?: number; last: number }
export interface LedgerRow { k: "buy" | "sale"; i: number; q: number; p: number; t: number; v: 0 | 1 }
export interface Ledger { v: 1; at: number; days: number; characters: string[]; items: LedgerItem[]; recent: LedgerRow[]; gold: [number, number][] }
export type LedgerAnswer = { kind: "ledger"; ledger: Ledger } | { kind: "empty" } | { kind: "unknown" };

export const validLedgerKey = (key: unknown): key is string => typeof key === "string" && /^[A-Za-z0-9_-]{24}$/.test(key);

/** The key in a pasted link or a bare key; null when there is none. */
export function ledgerKeyFrom(text: string): string | null {
  const raw = text.trim();
  if (validLedgerKey(raw)) return raw;
  try {
    const key = new URL(raw).searchParams.get("ledger");
    return validLedgerKey(key) ? key : null;
  } catch {
    return null;
  }
}

export async function fetchLedger(key: string, fetcher: typeof fetch = fetch): Promise<LedgerAnswer> {
  const res = await fetcher(`${LEDGER_API}?key=${encodeURIComponent(key)}`, { cache: "no-store" });
  if (res.status === 404) return { kind: "unknown" };
  if (!res.ok) throw new Error(`HTTP ${res.status}`);
  const body = (await res.json()) as Partial<Ledger> & { empty?: boolean };
  if (body.empty || body.v !== 1 || !Array.isArray(body.items)) return { kind: "empty" };
  return { kind: "ledger", ledger: { ...body, recent: body.recent ?? [], gold: body.gold ?? [], characters: body.characters ?? [] } as Ledger };
}

export interface LedgerTotals { profit: number; spent: number; earned: number; flips: number; goldNow: number | null; goldChange: number | null }

/** Headline numbers: profit, money spent and earned (after the cut), items sold at a profit, and gold now vs 30 days ago. */
export function ledgerTotals(ledger: Ledger): LedgerTotals {
  let profit = 0, spent = 0, earned = 0, flips = 0;
  for (const item of ledger.items) {
    profit += item.profit;
    spent += item.bc;
    earned += item.sn;
    if (item.sq > 0 && item.profit > 0) flips++;
  }
  const gold = ledger.gold;
  const last = gold.at(-1) ?? null;
  const monthAgo = last ? [...gold].reverse().find(([day]) => day <= last[0] - 30) ?? gold[0] ?? null : null;
  return { profit, spent, earned, flips, goldNow: last?.[1] ?? null, goldChange: last && monthAgo && monthAgo !== last ? last[1] - monthAgo[1] : null };
}

export type LedgerSort = "profit" | "loss" | "recent";

/** Items sorted for the list: best profit first, worst first, or most recently traded. */
export function sortLedgerItems(items: readonly LedgerItem[], sort: LedgerSort): LedgerItem[] {
  const out = [...items];
  if (sort === "profit") out.sort((a, b) => b.profit - a.profit);
  else if (sort === "loss") out.sort((a, b) => a.profit - b.profit);
  else out.sort((a, b) => b.last - a.last);
  return out;
}
