/**
 * Item histories kept packed in typed arrays (collector/weekly.ts loadHouse, used by the recaps).
 *
 * A house's 14 days of hourly rows are about 2.3 million rows: as parsed JSON arrays they take about 110 bytes each
 * (about 250 MB), more than the collector VM's heap budget allows. Packed, a row takes 8 bytes a value. The recap code
 * still reads `history.h` and `history.d` as ordinary row arrays: they are rebuilt on access, for the few items in use
 * at a time (a small cache), and give exactly the rows of the file (null where the file has null).
 */
import type { DayRow, HourRow, ItemHistory } from "./store.ts";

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

/** Rebuilt row arrays of the items used most recently (the recap code reads one item, or a recipe's few, at a time). */
const CACHE_ITEMS = 256;
const cache = new Map<PackedHistory, ItemHistory>();

export class PackedHistory implements ItemHistory {
  readonly hours: PackedRows;
  readonly days: PackedRows;
  constructor(history: ItemHistory) {
    this.hours = packRows(history.h);
    this.days = packRows(history.d);
  }
  private rows(): ItemHistory {
    let r = cache.get(this);
    if (r) {
      // Most recently used last.
      cache.delete(this);
      cache.set(this, r);
      return r;
    }
    r = { h: unpackRows<HourRow>(this.hours), d: unpackRows<DayRow>(this.days) };
    cache.set(this, r);
    if (cache.size > CACHE_ITEMS) cache.delete(cache.keys().next().value!);
    return r;
  }
  get h(): HourRow[] {
    return this.rows().h;
  }
  get d(): DayRow[] {
    return this.rows().d;
  }
}

/** Forget the rebuilt rows (between houses). */
export function clearPackedCache(): void {
  cache.clear();
}
