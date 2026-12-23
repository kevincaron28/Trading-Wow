/**
 * Event calendar with prices (23 Dec 2026, ROADMAP F4): WoW Forever's in-game events on the dates Blizzard posts, the items
 * each touches (its "event basket"), and how their prices moved before, during and after the event.
 *
 * The calendar is src/data/events.json, shared with the shows (studio3d/line_bank.py reads the same file). Dates come only
 * from Blizzard's own posts, each span with its source; an event with no spans (the Darkmoon Faire, until Blizzard posts
 * Forever dates) never shows. Blizzard gives days, not hours: a span runs from 00:00 UTC on its first day to 24:00 UTC on
 * its last.
 *
 * Before/during/after: each item's median daily close over the WINDOW days before the event, over the event's days, and
 * over the WINDOW days after it (and after against during, for the many holiday items that first list with the event);
 * the basket's change is the geometric mean of the items' changes (a 30 g pattern and a
 * 1 g spice count alike). It is computed from the app's own daily candles, says what moved, never why, and is complete
 * once the after window has passed.
 */
import raw from "../data/events.json?raw";
import type { Localized } from "./i18n.ts";
import type { RecipeBook } from "./crafting.ts";

export interface EventSpan {
  start: string;
  end: string;
  source: string;
}

/** A short plain fact from Blizzard's own post (what to do, who sells what, a dated moment), said by the shows word for word
 * (media/game_events.py). The app doesn't show these yet. */
export interface EventHighlight {
  kind: "do" | "vendor" | "date";
  text: string;
  short: string;
  source: string;
  day?: string;
}

export interface GameEvent {
  id: string;
  name: Localized;
  spans: EventSpan[];
  items: number[];
  reagents: number[];
  highlights?: EventHighlight[];
}

export const EVENTS: readonly GameEvent[] = (JSON.parse(raw) as { events: GameEvent[] }).events;

const DAY = 86_400;
/** Days compared before and after an event. */
export const WINDOW = 7;
/** Days an ended event stays on the strip (its after window, plus a week to read the comparison). */
export const SHOW_AFTER = 14;
/** Days ahead an announced event shows. */
export const SHOW_BEFORE = 7;

export const spanStart = (span: EventSpan): number => Date.parse(`${span.start}T00:00:00Z`) / 1000;
export const spanEnd = (span: EventSpan): number => Date.parse(`${span.end}T00:00:00Z`) / 1000 + DAY;

export interface EventNow {
  event: GameEvent;
  span: EventSpan;
  state: "soon" | "on" | "ended";
  /** Whole days until it starts ("soon"), until it ends ("on", the last day counts 1), or since it ended ("ended"). */
  days: number;
}

/** The events to show at `now` (unix seconds): running first, then coming up, then recently ended. */
export function eventsNow(now: number, events: readonly GameEvent[] = EVENTS): EventNow[] {
  const out: EventNow[] = [];
  for (const event of events)
    for (const span of event.spans) {
      const a = spanStart(span);
      const b = spanEnd(span);
      if (now >= a && now < b) out.push({ event, span, state: "on", days: Math.ceil((b - now) / DAY) });
      else if (now < a && a - now <= SHOW_BEFORE * DAY) out.push({ event, span, state: "soon", days: Math.ceil((a - now) / DAY) });
      else if (now >= b && now - b < SHOW_AFTER * DAY) out.push({ event, span, state: "ended", days: Math.floor((now - b) / DAY) });
    }
  const rank = { on: 0, soon: 1, ended: 2 } as const;
  return out.sort((x, y) => rank[x.state] - rank[y.state] || spanStart(x.span) - spanStart(y.span));
}

/** The event's basket: the items Blizzard's post names, then what the recipes using its event-only reagents make. */
export function eventBasket(event: GameEvent, book?: RecipeBook): number[] {
  const out = [...event.items];
  if (book && event.reagents.length)
    for (const r of book.all) if (r.reagents.some((g) => event.reagents.includes(g.id)) && !out.includes(r.item)) out.push(r.item);
  return out;
}

/** One day's closing price of an item (unix seconds of the day's start). */
export type DayPrice = { time: number; close: number };

export interface ItemWindows {
  item: number;
  before: number | null;
  during: number | null;
  after: number | null;
  /** During vs before, and after vs before, percent. */
  duringPct: number | null;
  afterPct: number | null;
  /** After vs during, percent: the one comparison left for items that first came with the event. */
  afterDuringPct: number | null;
}

export interface EventComparison {
  items: ItemWindows[];
  /** Geometric mean of the items' changes, percent, over the items that have both prices. */
  duringPct: number | null;
  afterPct: number | null;
  afterDuringPct: number | null;
  /** Items in each basket figure. */
  duringItems: number;
  afterItems: number;
  afterDuringItems: number;
  /** The after window has passed: the comparison is final. */
  complete: boolean;
}

/** Days with a price a window needs (of WINDOW, or of the event's days so far). */
export const MIN_DAYS = 3;

const median = (v: number[]): number | null => {
  if (!v.length) return null;
  const s = [...v].sort((a, b) => a - b);
  const m = s.length >> 1;
  return s.length % 2 ? s[m]! : (s[m - 1]! + s[m]!) / 2;
};

function windowMedian(days: readonly DayPrice[], from: number, to: number): number | null {
  const v = days.filter((d) => d.time >= from && d.time < to && d.close > 0).map((d) => d.close);
  return v.length >= MIN_DAYS ? median(v) : null;
}

function geoPct(ratios: number[]): number | null {
  if (!ratios.length) return null;
  return (Math.exp(ratios.reduce((a, r) => a + Math.log(r), 0) / ratios.length) - 1) * 100;
}

/**
 * Before, during and after one event span, from each item's daily closes. Only full days count: the during window ends at
 * `now` while the event runs, and the after window at `now` until it has passed.
 */
export function compareEvent(span: EventSpan, series: ReadonlyMap<number, readonly DayPrice[]>, now: number): EventComparison {
  const a = spanStart(span);
  const b = spanEnd(span);
  const today = Math.floor(now / DAY) * DAY;
  const items: ItemWindows[] = [];
  for (const [item, days] of series) {
    const before = windowMedian(days, a - WINDOW * DAY, a);
    const during = today > a ? windowMedian(days, a, Math.min(b, today)) : null;
    const after = today > b ? windowMedian(days, b, Math.min(b + WINDOW * DAY, today)) : null;
    const pct = (x: number | null) => (before && x ? (x / before - 1) * 100 : null);
    items.push({ item, before, during, after, duringPct: pct(during), afterPct: pct(after), afterDuringPct: during && after ? (after / during - 1) * 100 : null });
  }
  const dur = items.filter((i) => i.duringPct != null).map((i) => i.during! / i.before!);
  const aft = items.filter((i) => i.afterPct != null).map((i) => i.after! / i.before!);
  const ad = items.filter((i) => i.afterDuringPct != null).map((i) => i.after! / i.during!);
  return { items, duringPct: geoPct(dur), afterPct: geoPct(aft), afterDuringPct: geoPct(ad), duringItems: dur.length, afterItems: aft.length, afterDuringItems: ad.length, complete: today >= b + WINDOW * DAY };
}
