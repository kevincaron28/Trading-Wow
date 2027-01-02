/**
 * Item histories kept packed in typed arrays (collector/weekly.ts loadHouse, used by the recaps).
 *
 * A house's 14 days of hourly rows are about 2.3 million rows: as parsed JSON arrays they take about 110 bytes each
 * (about 250 MB), more than the collector VM's heap budget allows. Packed, a row takes 8 bytes a value. The recap code
 * still reads `history.h` and `history.d` as ordinary row arrays: they are rebuilt on access, for the few items in use
 * at a time (a small cache), and give exactly the rows of the file (null where the file has null).
 *
 * Hourly rows (since 3 Dec 2026) go to a shared column store: one Int32Array per column, in chunks, for all the items of
 * a house. A row takes 4 bytes a value instead of 8 (a house: about 65 MB instead of 130), and a scan of the hours,
 * prices or sales reads only those columns. On the collector VM a daily recap read the whole 130 MB back from swap
 * (84 s, 8 s of it CPU). An item with a value that is not a 32-bit integer keeps its own Float64 rows (exact either way).
 */
import { SOLD_GAP_HOURS, WEEK_HOURS, WEEK_SLACK_HOURS, type DayRow, type HourRow, type ItemHistory, type LatestRow } from "./store.ts";

/** Rows packed by column: values (NaN = null) and each row's length. */
export interface PackedRows {
  width: number;
  values: Float64Array;
  lengths: Uint8Array;
}

export function packRows(rows: readonly (readonly (number | null | undefined)[])[]): PackedRows {
  let width = 0;
  for (const r of rows) if (r.length > width) width = r.length;
  const values = new Float64Array(rows.length * width).fill(NaN);
  const lengths = new Uint8Array(rows.length);
  rows.forEach((r, i) => {
    lengths[i] = r.length;
    for (let j = 0; j < r.length; j++) {
      const x = r[j];
      if (x != null) values[i * width + j] = x;
    }
  });
  return { width, values, lengths };
}

export function unpackRows<T>(p: PackedRows): T[] {
  const out = new Array<T>(p.lengths.length);
  for (let i = 0; i < p.lengths.length; i++) {
    const n = p.lengths[i]!;
    const row = new Array<number | null>(n);
    for (let j = 0; j < n; j++) {
      const x = p.values[i * p.width + j]!;
      row[j] = Number.isNaN(x) ? null : x;
    }
    out[i] = row as T;
  }
  return out;
}

/** Hourly columns stored as 32-bit integers; this value stands for null (a value of the file never equals it). */
const NULL_I32 = -2147483648;
const MAX_COLS = 7;
const CHUNK_ROWS = 1 << 18;
interface Chunk {
  cols: Int32Array[];
  lengths: Uint8Array;
  used: number;
}
let chunks: Chunk[] = [];

/** Whether every hourly row fits the shared Int32 columns. */
function fitsInt32(rows: readonly (readonly (number | null | undefined)[])[]): boolean {
  for (const r of rows) {
    if (r.length > MAX_COLS) return false;
    for (const x of r) if (x != null && !(Number.isInteger(x) && x > NULL_I32 && x <= 2147483647 && !Object.is(x, -0))) return false;
  }
  return true;
}

/** Room for `n` rows in the shared columns: [chunk, first row]. */
function reserve(n: number): [Chunk, number] {
  let c = chunks[chunks.length - 1];
  if (!c || c.used + n > c.lengths.length) {
    const size = Math.max(CHUNK_ROWS, n);
    c = { cols: Array.from({ length: MAX_COLS }, () => new Int32Array(size)), lengths: new Uint8Array(size), used: 0 };
    chunks.push(c);
  }
  const off = c.used;
  c.used += n;
  return [c, off];
}

/** Rebuilt hourly rows of the items used most recently (the recap code reads one item, or a recipe's few, at a time). */
const CACHE_ITEMS = 256;
const cache = new Map<PackedHistory, HourRow[]>();

export class PackedHistory implements ItemHistory {
  /** Hourly rows in the shared Int32 columns (chunk, first row), or in rows of their own (`own`). */
  private readonly chunk: Chunk | null;
  private readonly off: number;
  private readonly n: number;
  private readonly own: PackedRows | null;
  readonly days: PackedRows;
  constructor(history: ItemHistory) {
    this.n = history.h.length;
    if (fitsInt32(history.h)) {
      const [c, off] = reserve(this.n);
      history.h.forEach((r, i) => {
        c.lengths[off + i] = r.length;
        for (let j = 0; j < MAX_COLS; j++) {
          const x = r[j];
          c.cols[j]![off + i] = x == null ? NULL_I32 : x;
        }
      });
      this.chunk = c;
      this.off = off;
      this.own = null;
    } else {
      this.chunk = null;
      this.off = 0;
      this.own = packRows(history.h);
    }
    this.days = packRows(history.d);
  }
  /** Hourly rows (without rebuilding them): count, hour of row i, value j of row i (null where the file has null). */
  get count(): number {
    return this.n;
  }
  hour(i: number): number {
    if (this.chunk) return this.chunk.cols[0]![this.off + i]!;
    return this.own!.values[i * this.own!.width]!;
  }
  value(i: number, j: number): number | null {
    if (this.chunk) {
      if (j >= this.chunk.lengths[this.off + i]!) return null;
      const x = this.chunk.cols[j]![this.off + i]!;
      return x === NULL_I32 ? null : x;
    }
    const p = this.own!;
    if (j >= p.lengths[i]!) return null;
    const x = p.values[i * p.width + j]!;
    return Number.isNaN(x) ? null : x;
  }
  /** The hourly rows as the file has them. */
  private unpackHours(): HourRow[] {
    if (!this.chunk) return unpackRows<HourRow>(this.own!);
    const out = new Array<HourRow>(this.n);
    for (let i = 0; i < this.n; i++) {
      const len = this.chunk.lengths[this.off + i]!;
      const row = new Array<number | null>(len);
      for (let j = 0; j < len; j++) row[j] = this.value(i, j);
      out[i] = row as HourRow;
    }
    return out;
  }
  /** How many rows have an hour <= h (rows are sorted by hour). */
  countUpTo(h: number): number {
    let lo = 0;
    let hi = this.count;
    while (lo < hi) {
      const mid = (lo + hi) >> 1;
      if (this.hour(mid) <= h) lo = mid + 1;
      else hi = mid;
    }
    return lo;
  }
  get h(): HourRow[] {
    let r = cache.get(this);
    if (r) {
      // Most recently used last.
      cache.delete(this);
      cache.set(this, r);
      return r;
    }
    r = this.unpackHours();
    cache.set(this, r);
    if (cache.size > CACHE_ITEMS) cache.delete(cache.keys().next().value!);
    return r;
  }
  /** Daily rows: a few per item, rebuilt on each access (reading them never rebuilds the hourly rows). */
  get d(): DayRow[] {
    return unpackRows<DayRow>(this.days);
  }
}

/**
 * Forget the rebuilt rows, and start new shared columns (between houses): histories packed before keep their own
 * columns, freed with them.
 */
export function clearPackedCache(): void {
  cache.clear();
  chunks = [];
}

/**
 * store.ts latestRow over the first `n` hourly rows, read from the packed columns without rebuilding them (the replays
 * of flips and crafts ask it for every item at every step). Same result as latestRow({ h: history.h.slice(0, n) }).
 */
export function latestRowPacked(p: PackedHistory, n: number): LatestRow | null {
  if (n <= 0) return null;
  const last = n - 1;
  const L = p.hour(last);
  let dayAgo = -1;
  for (let i = last; i >= 0; i--) {
    if (p.hour(i) <= L - 24) {
      dayAgo = i;
      break;
    }
  }
  if (dayAgo < 0 && p.hour(0) <= L - 12) dayAgo = 0;
  let sum = 0;
  let count = 0;
  for (let i = last; i >= 0 && p.hour(i) > L - 24 * 7; i--) {
    sum += p.value(i, 2)!;
    count++;
  }
  const avg = Math.round(sum / count);
  let weekAgo = 0;
  for (let i = last; i >= 0; i--) {
    if (p.hour(i) > L - WEEK_HOURS) continue;
    if (p.hour(i) >= L - WEEK_HOURS - WEEK_SLACK_HOURS) weekAgo = p.value(i, 2)!;
    break;
  }
  const hourAgo = n >= 2 && p.hour(n - 2) >= L - 3 ? p.value(n - 2, 2)! : 0;
  const counted = (fromH: number) => {
    let sold = 0;
    let hours = 0;
    for (let i = 0; i <= last; i++) {
      const sl = p.value(i, 5);
      if (p.hour(i) <= fromH || sl == null || sl < 0) continue;
      sold += sl;
      hours += i > 0 ? Math.min(p.hour(i) - p.hour(i - 1), SOLD_GAP_HOURS) : 1;
    }
    return { sold, hours };
  };
  const day = counted(L - 24);
  const sold = day.hours < 3 ? -1 : Math.round((day.sold / day.hours) * 24);
  const wk = counted(L - 24 * 7);
  const soldWeek = wk.hours < 6 ? -1 : Math.round((wk.sold / wk.hours) * 24);
  return [p.value(last, 1)!, p.value(last, 2)!, p.value(last, 3)!, p.value(last, 4)!, dayAgo >= 0 ? p.value(dayAgo, 2)! : 0, avg, sold, hourAgo, soldWeek, weekAgo];
}
