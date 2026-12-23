/**
 * Weekly WoW: Forever economy report (media/ROADMAP.md F10): one web page per week for all four regions, built from
 * GoldCandle's own weekly recap files and indexes. Nothing is computed that the files do not already hold: every figure
 * on the page is a figure of a recap file (collector/recaps.ts, collector/weekly.ts) or of the US index series it was
 * taken from (index/113.json). It says what moved, never why, and gives no buy or sell advice.
 *
 *   node collector/weekly-report.ts fetch <baseUrl> <dataDir> [--key YYYY-MM-DD]   download what the page needs
 *   node collector/weekly-report.ts build <dataDir> <outDir> [--key YYYY-MM-DD]    write <key>.html and <key>.json
 *   node collector/weekly-report.ts publish <outDir> [--key K] [--switch <file>]     upload to R2, only with the switch
 *
 * <dataDir> has the R2 layout (docs/R2_DATA.md): the US at the top (recap/113/, index/, items.json, meta.json), the other
 * regions under eu/, kr/ and tw/. `fetch` takes `https://data.kcaron.top/` (or the data branch for the US only).
 *
 * The week: the US weekly recap (reset to reset, Tuesday 15:00 UTC) given by --key, or the newest one. Each other region
 * takes its own weekly recap (its own reset: Europe Wednesday 04:00 UTC, Korea and Taiwan Wednesday 23:00 UTC) that
 * overlaps the US week the most, at least half a week (MIN_OVERLAP_H); without one it is listed as not ready. Each
 * region is read on its PvP Horde house (REPORT_HOUSE, the house the shows read). The indexes exist for the US only
 * (collector/publish-region.sh builds none elsewhere), so only the US section has them.
 *
 * Publishing is a public post, so it is off unless the switch file GOLDCANDLE_WEEKLY_PAGE exists at the repository root
 * (delete it to turn publishing off again). With it, `publish` uploads to the R2 bucket behind data.kcaron.top:
 *   reports/weekly/<key>.html   the page   (https://data.kcaron.top/reports/weekly/<key>.html)
 *   reports/weekly/<key>.json   its figures, for the podcast (item 28)
 *   reports/weekly/latest.json  { key, html, json } of the newest page
 */
import { existsSync, mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { dirname, join, resolve } from "node:path";
import { fileURLToPath } from "node:url";
import { REGIONS, regionPrefix, type Region } from "./regions.ts";
import { putObject, r2ConfigFromEnv } from "./r2.ts";

export const REPORT_HOUSE = 113;
/** A region's week must overlap the US week by at least this many hours (half a week). */
export const MIN_OVERLAP_H = 84;
/** The index line needs this many hourly points over the week (as the weekly show's index chart, media/index_chart.py). */
export const MIN_LINE_POINTS = 48;
/** A longer gap breaks the index line (an end value up to 3 hours old is what the recap accepts). */
export const LINE_GAP_H = 3;
/** Rows per list on the page. */
export const ROWS = 5;
export const SWITCH_FILE = "GOLDCANDLE_WEEKLY_PAGE";
export const R2_DIR = "reports/weekly/";
export const PUBLIC_BASE = "https://data.kcaron.top/";

export const REGION_NAME: Record<Region, string> = { us: "Americas (US)", eu: "Europe", kr: "Korea", tw: "Taiwan" };
const HOUR = 3_600;

type Row5 = [number, number, number, number, number];
type Traded = [number, number, number, number, number | null];
/** The parts of a weekly recap file (recap/<house>/weekly-<key>.json) the page reads. */
export interface WeeklyRecapFile {
  house: number;
  kind?: string;
  key: string;
  start: number;
  end: number;
  indexes: [string, number, number, number][] | null;
  risers: Row5[] | null;
  fallers: Row5[] | null;
  traded?: Traded[] | null;
  volume?: { perDay: number; prevPerDay: number | null; change: number | null } | null;
  salesKnown?: boolean;
}
export type ListEntry = [string, number, number];
export interface RecapListFile { weekly: ListEntry[] }
/** items.json rows: [English name, French name, quality, class, subclass, icon]. */
export type CatalogRows = Record<string, [string, string, number, number, number, string]>;

export interface RegionData {
  region: Region;
  list: RecapListFile | null;
  /** The weekly recaps that were read, by key. */
  recaps: Record<string, WeeklyRecapFile>;
  catalog: CatalogRows | null;
  iconBase?: string;
}
export interface ReportInput {
  key?: string;
  regions: RegionData[];
  /** index/meta.json names (US). */
  indexNames: Record<string, string>;
  /** index/113.json "indexes" (US): id -> hourly [hour, value]. */
  indexSeries: Record<string, { hourly: [number, number][] }>;
}

export interface ItemRow { item: number; name: string; icon: string; quality: number }
export interface MoverRow extends ItemRow { before: number; after: number; change: number; soldPerDay: number }
export interface BusyRow extends ItemRow { goldPerDay: number; soldPerDay: number; price: number; change: number | null }
export interface RegionReport {
  region: Region;
  name: string;
  house: number;
  status: "ok" | "not-ready" | "missing";
  key: string | null;
  start: number | null;
  end: number | null;
  indexes: { id: string; name: string; before: number; after: number; change: number }[] | null;
  /** GoldCandle 100 over the week, one point per published hour (US only), or null. */
  line: [number, number][] | null;
  risers: MoverRow[];
  fallers: MoverRow[];
  busiest: BusyRow[];
  volume: { perDay: number; prevPerDay: number | null; change: number | null } | null;
  salesKnown: boolean;
  notes: string[];
}
export interface Report {
  v: 1;
  key: string;
  start: number;
  end: number;
  house: number;
  regions: RegionReport[];
}

const num = (x: unknown): x is number => typeof x === "number" && Number.isFinite(x);

/** The list entry of a region's weekly recap that overlaps (start, end] the most, at least MIN_OVERLAP_H hours. */
export function pickWeek(list: RecapListFile | null | undefined, start: number, end: number): ListEntry | null {
  let best: ListEntry | null = null;
  let bestOverlap = MIN_OVERLAP_H * HOUR - 1;
  for (const e of list?.weekly ?? []) {
    if (!Array.isArray(e) || !num(e[1]) || !num(e[2])) continue;
    const overlap = Math.min(end, e[2]) - Math.max(start, e[1]);
    if (overlap > bestOverlap) [best, bestOverlap] = [e, overlap];
  }
  return best;
}

/** The US week: the list entry for `key`, or the newest. */
export function usWeek(list: RecapListFile | null | undefined, key?: string): ListEntry | null {
  const weeks = list?.weekly ?? [];
  return (key ? weeks.find((e) => e[0] === key) : weeks[0]) ?? null;
}

/**
 * The GoldCandle 100's hourly points from the recap's start value to its end value, picked as collector/weekly.ts picks
 * them (media/index_chart.py window), and kept only when they give the recap's own two figures; else null.
 */
export function indexLine(hourly: [number, number][] | undefined, start: number, end: number, before: number, after: number): [number, number][] | null {
  const pts = (hourly ?? []).filter((r) => Array.isArray(r) && num(r[0]) && num(r[1]) && r[1] > 0).map((r) => [r[0], r[1]] as [number, number]).sort((a, b) => a[0] - b[0]);
  const sh = Math.floor(start / HOUR), eh = Math.floor(end / HOUR);
  const last = [...pts].reverse().find((p) => p[0] <= eh);
  if (!last || last[0] < eh - LINE_GAP_H) return null;
  const first = [...pts].reverse().find((p) => p[0] <= sh) ?? pts.find((p) => p[0] > sh && p[0] < eh);
  if (!first) return null;
  const rows = pts.filter((p) => p[0] >= first[0] && p[0] <= last[0]);
  if (rows.length < MIN_LINE_POINTS) return null;
  if (Math.abs(rows[0]![1] - before) >= 0.005 || Math.abs(rows[rows.length - 1]![1] - after) >= 0.005) return null;
  return rows;
}

/** "+81%", "-4.2%": whole numbers from 10% up, one decimal below (src/lib/weekly.ts pctText). */
export function pct(v: number, signed = true): string {
  const abs = Math.abs(v);
  const n = abs >= 10 ? Math.round(abs).toString() : abs.toFixed(1);
  return `${signed ? (v > 0 ? "+" : v < 0 ? "-" : "") : ""}${n}%`;
}
/** "12g 39s 81c", as in the game (src/lib/money.ts formatMoney, English). */
export function money(copper: number): string {
  const v = Math.round(Math.abs(copper));
  const g = Math.floor(v / 10_000), s = Math.floor((v % 10_000) / 100), c = v % 100;
  const parts: string[] = [];
  if (g > 0) parts.push(`${g.toLocaleString("en-US")}g`);
  if (s > 0) parts.push(`${s}s`);
  if (c > 0 || !parts.length) parts.push(`${c}c`);
  return (copper < 0 && v > 0 ? "-" : "") + parts.join(" ");
}
/** Whole gold, grouped: "735,005 gold". */
export const gold = (copper: number): string => `${Math.round(copper / 10_000).toLocaleString("en-US")} gold`;
export const points = (v: number): string => v.toFixed(2);
const rose = (c: number) => (c > 0 ? "rose" : c < 0 ? "fell" : "held");

function itemRow(id: number, catalog: CatalogRows | null): ItemRow | null {
  const row = catalog?.[String(id)];
  if (!row || !row[0]) return null;
  return { item: id, name: row[0], icon: String(row[5] ?? ""), quality: num(row[2]) ? row[2] : 1 };
}

/** One region's section, from its recap file only. */
export function regionReport(d: RegionData, entry: ListEntry | null, input: ReportInput, status?: RegionReport["status"]): RegionReport {
  const base: RegionReport = { region: d.region, name: REGION_NAME[d.region], house: REPORT_HOUSE, status: "missing", key: null, start: null, end: null, indexes: null, line: null, risers: [], fallers: [], busiest: [], volume: null, salesKnown: false, notes: [] };
  if (!entry) return { ...base, status: status ?? (d.list ? "not-ready" : "missing") };
  const r = d.recaps[entry[0]];
  if (!r || r.house !== REPORT_HOUSE || r.start !== entry[1] || r.end !== entry[2]) return { ...base, status: "missing", key: entry[0], start: entry[1], end: entry[2] };
  const out: RegionReport = { ...base, status: "ok", key: r.key, start: r.start, end: r.end, salesKnown: r.salesKnown !== false };
  const indexes = (r.indexes ?? []).filter((x) => Array.isArray(x) && typeof x[0] === "string" && num(x[1]) && num(x[2]) && num(x[3]));
  if (indexes.length) {
    out.indexes = indexes.map(([id, before, after, change]) => ({ id, name: input.indexNames[id] ?? id, before, after, change }));
    const gl = out.indexes.find((x) => x.id === "gl100");
    if (gl) out.line = indexLine(input.indexSeries.gl100?.hourly, r.start, r.end, gl.before, gl.after);
  }
  const movers = (rows: Row5[] | null | undefined) =>
    (rows ?? []).flatMap((x) => {
      const it = Array.isArray(x) && x.slice(0, 5).every(num) ? itemRow(x[0], d.catalog) : null;
      return it ? [{ ...it, before: x[1], after: x[2], change: x[3], soldPerDay: x[4] }] : [];
    }).slice(0, ROWS);
  out.risers = movers(r.risers).filter((x) => x.change > 0);
  out.fallers = movers(r.fallers).filter((x) => x.change < 0);
  out.busiest = (r.traded ?? []).flatMap((x) => {
    const it = Array.isArray(x) && x.slice(0, 4).every(num) ? itemRow(x[0], d.catalog) : null;
    return it ? [{ ...it, goldPerDay: x[1], soldPerDay: x[2], price: x[3], change: num(x[4]) ? x[4] : null }] : [];
  }).slice(0, ROWS);
  const v = r.volume;
  if (out.salesKnown && v && num(v.perDay) && v.perDay > 0) out.volume = { perDay: v.perDay, prevPerDay: num(v.prevPerDay) ? v.prevPerDay : null, change: num(v.change) ? v.change : null };
  out.notes = notes(out);
  return out;
}

/** Plain sentences, each one restating figures of the section. No cause, no forecast, no advice. */
export function notes(s: RegionReport): string[] {
  const out: string[] = [];
  const gl = s.indexes?.find((x) => x.id === "gl100");
  if (gl) out.push(`The GoldCandle 100 ${rose(gl.change)}${gl.change ? " " + pct(gl.change, false) : ""} over the week, from ${points(gl.before)} to ${points(gl.after)} points.`);
  const sectors = (s.indexes ?? []).filter((x) => x.id !== "gl100" && x.id !== "raidprep").sort((a, b) => Math.abs(b.change) - Math.abs(a.change) || a.id.localeCompare(b.id));
  const top = sectors[0];
  if (top) out.push(`Among the sector indexes, ${top.name} moved most: ${pct(top.change)}.`);
  const up = s.risers[0];
  if (up) out.push(`Biggest riser among busy items: ${up.name}, ${pct(up.change)} to ${money(up.after)}.`);
  const down = s.fallers[0];
  if (down) out.push(`Biggest faller: ${down.name}, ${pct(down.change)} to ${money(down.after)}.`);
  const busy = s.busiest[0];
  if (busy) out.push(`Most gold traded: ${busy.name}, about ${gold(busy.goldPerDay)} a day (${Math.round(busy.soldPerDay).toLocaleString("en-US")} sold a day).`);
  if (s.volume) {
    const c = s.volume.change;
    out.push(`Gold traded a day on busy items: about ${gold(s.volume.perDay)}${c == null ? "." : Math.abs(c) < 1 ? ", about the same as the week before." : `, ${c > 0 ? "up" : "down"} ${pct(c, false)} on the week before.`}`);
  } else if (!s.salesKnown) out.push("Sales are not known for this week: Blizzard did not refresh the auction house often enough to count them.");
  return out;
}

/** The report's figures, from the input files only. Null without a US week. */
export function buildReport(input: ReportInput): Report | null {
  const us = input.regions.find((r) => r.region === "us");
  const week = usWeek(us?.list, input.key);
  if (!us || !week) return null;
  const regions = REGIONS.map((region) => {
    const d = input.regions.find((r) => r.region === region) ?? { region, list: null, recaps: {}, catalog: null };
    return regionReport(d, region === "us" ? week : pickWeek(d.list, week[1], week[2]), input);
  });
  return { v: 1, key: week[0], start: week[1], end: week[2], house: REPORT_HOUSE, regions };
}

// ---------------------------------------------------------------------------------------------------------------------
// The page: static HTML in the app's dark theme (src/styles.css, src/recap/recap.css), no script.

const esc = (s: string) => s.replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" })[c]!);
const dateText = (sec: number, o: Intl.DateTimeFormatOptions) => new Date(sec * 1000).toLocaleDateString("en-US", { timeZone: "UTC", ...o });
/** "15 – 22 Dec 2026". */
export function periodText(start: number, end: number): string {
  return `${dateText(start, { day: "numeric", month: "short" })} – ${dateText(end, { day: "numeric", month: "short", year: "numeric" })}`;
}
const timeText = (sec: number) => `${dateText(sec, { weekday: "short", day: "numeric", month: "short" })} ${new Date(sec * 1000).toISOString().slice(11, 16)} UTC`;
const pill = (v: number | null) => `<span class="pill ${v == null ? "" : v >= 0 ? "up" : "down"}">${v == null ? "–" : esc(pct(v))}</span>`;

function icon(r: ItemRow, base: string): string {
  return r.icon ? `<img class="item-icon q${r.quality}" src="${esc(base + r.icon)}.jpg" width="32" height="32" alt="">` : `<span class="item-icon q${r.quality}"></span>`;
}

/** The GoldCandle 100's line over the week, as an SVG (gaps over LINE_GAP_H hours break it). */
export function lineSvg(rows: [number, number][], w = 1040, h = 220): string {
  const pad = 8, x0 = rows[0]![0], x1 = rows[rows.length - 1]![0];
  const vs = rows.map((r) => r[1]);
  const lo = Math.min(...vs), hi = Math.max(...vs), span = hi - lo || 1;
  const X = (hr: number) => pad + ((hr - x0) / (x1 - x0 || 1)) * (w - 2 * pad);
  const Y = (v: number) => pad + (1 - (v - lo) / span) * (h - 2 * pad);
  const segs: string[] = [];
  let cur: string[] = [];
  rows.forEach((r, i) => {
    if (i && r[0] - rows[i - 1]![0] > LINE_GAP_H) (segs.push(cur.join(" ")), (cur = []));
    cur.push(`${X(r[0]).toFixed(1)},${Y(r[1]).toFixed(1)}`);
  });
  segs.push(cur.join(" "));
  const up = rows[rows.length - 1]![1] >= rows[0]![1];
  const start = Y(rows[0]![1]).toFixed(1);
  return `<svg class="line" viewBox="0 0 ${w} ${h}" width="100%" height="${h}" role="img" aria-label="GoldCandle 100 over the week">` +
    `<line x1="${pad}" x2="${w - pad}" y1="${start}" y2="${start}" class="ref"/>` +
    segs.filter((s) => s.includes(" ")).map((s) => `<polyline points="${s}" class="${up ? "up" : "down"}"/>`).join("") +
    `<text x="${pad + 4}" y="${Number(start) - 6}" class="lbl">Start of week ${points(rows[0]![1])}</text>` +
    `<text x="${w - pad - 4}" y="${(Y(rows[rows.length - 1]![1]) - 8).toFixed(1)}" text-anchor="end" class="lbl">${points(rows[rows.length - 1]![1])}</text></svg>`;
}

function moverList(title: string, rows: MoverRow[], base: string): string {
  if (!rows.length) return `<div class="card"><h3>${title}</h3><p class="muted">Nothing met the rules this week.</p></div>`;
  return `<div class="card"><h3>${title}</h3><ul class="rows">${rows.map((r) =>
    `<li>${icon(r, base)}<span class="name">${esc(r.name)}<small class="muted">${Math.round(r.soldPerDay).toLocaleString("en-US")} sold a day · was ${esc(money(r.before))}</small></span><span class="price">${esc(money(r.after))}</span>${pill(r.change)}</li>`).join("")}</ul></div>`;
}

function busyList(rows: BusyRow[], base: string, salesKnown: boolean): string {
  if (!rows.length) return `<div class="card"><h3>Busiest items</h3><p class="muted">${salesKnown ? "Nothing met the rules this week." : "Sales are not known for this week."}</p></div>`;
  return `<div class="card"><h3>Busiest items <span class="muted">gold traded a day · price change over the week</span></h3><ul class="rows">${rows.map((r) =>
    `<li>${icon(r, base)}<span class="name">${esc(r.name)}<small class="muted">${Math.round(r.soldPerDay).toLocaleString("en-US")} sold a day · now ${esc(money(r.price))}</small></span><span class="price">${esc(gold(r.goldPerDay))}</span>${pill(r.change)}</li>`).join("")}</ul></div>`;
}

function regionSection(s: RegionReport, iconBase: string): string {
  const head = `<header class="sec-head"><h2>${esc(s.name)}</h2><span class="muted">PvP · Horde${s.start != null && s.end != null ? ` · ${esc(timeText(s.start))} to ${esc(timeText(s.end))}` : ""}</span></header>`;
  if (s.status !== "ok") {
    const why = s.status === "not-ready" ? "This region's week is not finished or not built yet." : "No weekly recap for this region was read for this page.";
    return `<section class="region">${head}<p class="muted">${why}</p></section>`;
  }
  const gl = s.indexes?.find((x) => x.id === "gl100");
  const hero = gl ? `<div class="card hero"><div class="hero-top"><div><span class="kicker">GoldCandle 100</span><div class="hero-value"><b>${points(gl.after)}</b>${pill(gl.change)}</div><span class="muted">was ${points(gl.before)} at the start of the week · the 100 most traded items</span></div></div>${s.line ? lineSvg(s.line) : ""}</div>` : "";
  const sectors = (s.indexes ?? []).filter((x) => x.id !== "gl100");
  const tiles = sectors.length ? `<div class="card"><h3>Sector indexes</h3><div class="tiles">${sectors.map((x) =>
    `<div class="tile ${x.change >= 0 ? "t-up" : "t-down"}" style="--heat:${Math.min(0.6, Math.abs(x.change) / 60).toFixed(2)}"><span>${esc(x.name)}</span><b>${points(x.after)}</b><em>${esc(pct(x.change))}</em></div>`).join("")}</div></div>` : "";
  const noIndex = s.indexes ? "" : `<p class="muted small">GoldCandle's indexes are computed for the US houses only so far.</p>`;
  const vol = s.volume ? `<div class="stat"><span class="muted">Gold traded a day (busy items)</span><b>${esc(gold(s.volume.perDay))}</b>${s.volume.change != null ? pill(s.volume.change) : ""}<span class="muted">${s.volume.prevPerDay != null ? `week before: ${esc(gold(s.volume.prevPerDay))}` : ""}</span></div>` : "";
  return `<section class="region">${head}${hero}${tiles}${noIndex}${vol}` +
    `<ul class="notes">${s.notes.map((n) => `<li>${esc(n)}</li>`).join("")}</ul>` +
    `<div class="cols">${moverList("Biggest risers", s.risers, iconBase)}${moverList("Biggest fallers", s.fallers, iconBase)}</div>${busyList(s.busiest, iconBase, s.salesKnown)}</section>`;
}

function overviewTable(rep: Report): string {
  const row = (s: RegionReport) => s.status !== "ok"
    ? `<tr><td>${esc(s.name)}</td><td colspan="4" class="muted">${s.status === "not-ready" ? "week not finished or not built yet" : "not read for this page"}</td></tr>`
    : `<tr><td>${esc(s.name)}</td><td>${s.volume ? esc(gold(s.volume.perDay)) + (s.volume.change != null ? " " + pill(s.volume.change) : "") : "–"}</td><td>${s.risers[0] ? `${esc(s.risers[0].name)} ${pill(s.risers[0].change)}` : "–"}</td><td>${s.fallers[0] ? `${esc(s.fallers[0].name)} ${pill(s.fallers[0].change)}` : "–"}</td><td>${s.busiest[0] ? esc(s.busiest[0].name) : "–"}</td></tr>`;
  return `<div class="card"><h3>The four regions at a glance</h3><table><thead><tr><th>Region</th><th>Gold traded a day</th><th>Biggest riser</th><th>Biggest faller</th><th>Most gold traded</th></tr></thead><tbody>${rep.regions.map(row).join("")}</tbody></table></div>`;
}

const CSS = `
:root{--bg:#0f1218;--surface:#161a22;--surface-2:#1d2230;--border:#262c3a;--text:#ecebe6;--muted:#8b92a1;--accent:#e3b341;--accent-soft:rgba(227,179,65,.28);--up:#2fbf71;--down:#ef5f57;--q0:#9d9d9d;--q1:#ecebe6;--q2:#3ad25a;--q3:#4d8ff0;--q4:#b46cf2;--q5:#ff8a1f;color-scheme:dark}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--text);font:16px/1.45 "Inter","Segoe UI",Roboto,system-ui,sans-serif}
main{max-width:1120px;margin:0 auto;padding:32px 24px 24px;display:flex;flex-direction:column;gap:22px}
.muted{color:var(--muted)}.small{font-size:14px;margin:0}
.top{display:flex;align-items:flex-end;justify-content:space-between;gap:24px;padding-bottom:18px;border-bottom:2px solid var(--accent)}
.kicker{color:var(--accent);font-weight:700;font-size:15px;letter-spacing:.04em;text-transform:uppercase}
h1{margin:6px 0 0;font-size:38px;line-height:1.1}.date{font-size:20px;font-weight:600;color:var(--muted);white-space:nowrap}
.lede{margin:0;font-size:17px}
.card{background:var(--surface);border:1px solid var(--border);border-radius:14px;padding:16px 20px}
.card h3{margin:0 0 10px;font-size:19px}.card h3 .muted{font-size:14px;font-weight:500}
.region{display:flex;flex-direction:column;gap:16px;padding-top:8px}
.sec-head{display:flex;align-items:baseline;justify-content:space-between;gap:16px;flex-wrap:wrap;border-bottom:1px solid var(--border);padding-bottom:8px}
.sec-head h2{margin:0;font-size:28px}
.hero-value{display:flex;align-items:center;gap:14px;margin:4px 0}.hero-value b{font-size:48px;line-height:1;font-variant-numeric:tabular-nums}
svg.line{display:block;margin-top:12px}svg.line polyline{fill:none;stroke-width:2.5}svg.line .up{stroke:var(--up)}svg.line .down{stroke:var(--down)}
svg.line .ref{stroke:var(--muted);stroke-dasharray:4 6;opacity:.5}svg.line .lbl{fill:var(--muted);font-size:13px}
.pill{display:inline-block;min-width:68px;text-align:center;padding:4px 8px;border-radius:6px;font-size:14px;font-weight:700;font-variant-numeric:tabular-nums;background:var(--surface-2);color:var(--muted)}
.pill.up{background:var(--up);color:#fff}.pill.down{background:var(--down);color:#fff}
.tiles{display:grid;grid-template-columns:repeat(4,1fr);gap:10px}
.tile{display:flex;flex-direction:column;gap:2px;padding:10px 12px;border-radius:10px;border:1px solid var(--border);color:#fff}
.tile.t-up{background:color-mix(in srgb,var(--up) calc(var(--heat)*100%),var(--surface-2))}.tile.t-down{background:color-mix(in srgb,var(--down) calc(var(--heat)*100%),var(--surface-2))}
.tile span{font-weight:600;font-size:15px}.tile b{font-size:22px;font-variant-numeric:tabular-nums}.tile em{font-style:normal;font-weight:700}
.stat{display:flex;align-items:center;gap:14px;flex-wrap:wrap}.stat b{font-size:26px}
.notes{margin:0;padding-left:20px;display:flex;flex-direction:column;gap:4px}
.cols{display:grid;grid-template-columns:1fr 1fr;gap:16px;align-items:start}
.rows{list-style:none;margin:0;padding:0}.rows li{display:grid;grid-template-columns:36px minmax(0,1fr) auto 76px;align-items:center;gap:10px;padding:7px 0;border-bottom:1px solid var(--border)}
.rows li:last-child{border-bottom:0}.rows .name{display:flex;flex-direction:column;overflow:hidden}.rows .name small{font-size:13px}.rows .price{text-align:right;font-variant-numeric:tabular-nums;white-space:nowrap}
.item-icon{display:inline-block;width:32px;height:32px;border-radius:7px;border:1.5px solid var(--border);background:var(--surface-2);object-fit:cover}
.item-icon.q2{border-color:var(--q2)}.item-icon.q3{border-color:var(--q3)}.item-icon.q4{border-color:var(--q4)}.item-icon.q5{border-color:var(--q5)}
table{width:100%;border-collapse:collapse}th,td{text-align:left;padding:8px 6px;border-bottom:1px solid var(--border);vertical-align:middle}th{color:var(--muted);font-size:13px;text-transform:uppercase;letter-spacing:.03em}td .pill{min-width:0;margin-left:6px}
footer{display:flex;flex-direction:column;gap:6px;font-size:14px;color:var(--muted);border-top:1px solid var(--border);padding-top:14px}
.brand{color:var(--accent);font-weight:700}
@media (max-width:760px){.cols{grid-template-columns:1fr}.tiles{grid-template-columns:repeat(2,1fr)}.top{flex-direction:column;align-items:flex-start}h1{font-size:30px}}
`;

/** The whole page. iconBase: Blizzard's render server (meta.json iconBase). */
export function renderHtml(rep: Report, iconBase = "https://render.worldofwarcraft.com/forever-us/icons/56/"): string {
  const title = `WoW: Forever economy, week of ${periodText(rep.start, rep.end)}`;
  const ready = rep.regions.filter((r) => r.status === "ok").map((r) => r.name);
  return `<!doctype html>
<html lang="en"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>${esc(title)} · GoldCandle</title>
<meta name="description" content="${esc(`GoldCandle's weekly WoW: Forever auction house report for ${periodText(rep.start, rep.end)}: indexes, biggest movers and busiest items, from GoldCandle's own price data.`)}">
<style>${CSS}</style></head>
<body data-ready="1"><main>
<header class="top"><div><span class="kicker">GoldCandle weekly report · WoW: Forever</span><h1>The auction house, week by week</h1></div><span class="date">${esc(periodText(rep.start, rep.end))}</span></header>
<p class="lede">What moved on the WoW: Forever auction houses over the week, from GoldCandle's own hourly prices. Each region is read on its PvP Horde house and over its own week, from one weekly reset to the next. ${ready.length ? `Regions in this report: ${esc(ready.join(", "))}.` : ""}</p>
${overviewTable(rep)}
${rep.regions.map((s) => regionSection(s, iconBase)).join("\n")}
<footer>
<span>Every figure comes from GoldCandle's weekly recap files and indexes, built from Blizzard's auction house data at each Blizzard refresh. This page reports what moved, not why, and it is not buying or selling advice.</span>
<span>Movers: items selling 10+ a day, 500+ gold traded a day, priced 1 gold or more at both ends. Prices are the median of 7 hourly market prices. Busiest items: the most gold traded a day on items selling 5+ a day.</span>
<span><span class="brand">GoldCandle</span> · not affiliated with Blizzard Entertainment.</span>
</footer>
</main></body></html>
`;
}

// ---------------------------------------------------------------------------------------------------------------------
// Files.

const readJsonIf = <T>(path: string): T | null => {
  try {
    return existsSync(path) ? (JSON.parse(readFileSync(path, "utf8")) as T) : null;
  } catch {
    return null;
  }
};

/** Read the input from a data directory with the R2 layout. */
export function loadInput(dataDir: string, key?: string): ReportInput {
  const usCat = readJsonIf<CatalogRows>(join(dataDir, "items.json"));
  const regions: RegionData[] = REGIONS.map((region) => {
    const p = join(dataDir, regionPrefix(region));
    const list = readJsonIf<RecapListFile>(join(p, "recap", String(REPORT_HOUSE), "list.json"));
    const recaps: Record<string, WeeklyRecapFile> = {};
    for (const [k] of list?.weekly ?? []) {
      const r = readJsonIf<WeeklyRecapFile>(join(p, "recap", String(REPORT_HOUSE), `weekly-${k}.json`));
      if (r) recaps[k] = r;
    }
    const own = region === "us" ? null : readJsonIf<CatalogRows>(join(p, "items.json"));
    return { region, list, recaps, catalog: own || usCat ? { ...(own ?? {}), ...(usCat ?? {}) } : null, iconBase: readJsonIf<{ iconBase?: string }>(join(p, "meta.json"))?.iconBase };
  });
  const meta = readJsonIf<{ indexes: { id: string; name: { en: string } }[] }>(join(dataDir, "index", "meta.json"));
  const series = readJsonIf<{ indexes: Record<string, { hourly: [number, number][] }> }>(join(dataDir, "index", `${REPORT_HOUSE}.json`));
  return { key, regions, indexNames: Object.fromEntries((meta?.indexes ?? []).map((x) => [x.id, x.name.en])), indexSeries: series?.indexes ?? {} };
}

/** Download what the page needs into dataDir. A file that fails is left out (its region shows as not read). */
export async function fetchInput(baseUrl: string, dataDir: string, key?: string, log: (s: string) => void = console.log): Promise<void> {
  const base = baseUrl.endsWith("/") ? baseUrl : `${baseUrl}/`;
  const get = async (path: string): Promise<boolean> => {
    try {
      const res = await fetch(`${base}${path}`, { headers: { "Accept-Encoding": "gzip" } });
      if (!res.ok) throw new Error(`HTTP ${res.status}`);
      const text = await res.text();
      JSON.parse(text);
      mkdirSync(dirname(join(dataDir, path)), { recursive: true });
      writeFileSync(join(dataDir, path), text);
      return true;
    } catch (e) {
      log(`skipped ${path}: ${(e as Error).message}`);
      return false;
    }
  };
  for (const f of ["meta.json", "items.json", "index/meta.json", `index/${REPORT_HOUSE}.json`]) await get(f);
  let week: ListEntry | null = null;
  for (const region of REGIONS) {
    const p = regionPrefix(region);
    const listPath = `${p}recap/${REPORT_HOUSE}/list.json`;
    if (!(await get(listPath))) continue;
    if (region !== "us") for (const f of ["meta.json", "items.json"]) await get(p + f);
    const list = readJsonIf<RecapListFile>(join(dataDir, listPath));
    const entry = region === "us" ? (week = usWeek(list, key)) : week ? pickWeek(list, week[1], week[2]) : null;
    if (entry) await get(`${p}recap/${REPORT_HOUSE}/weekly-${entry[0]}.json`);
  }
}

/** Write <key>.html, <key>.json and report.json (the same figures, for `publish`) into outDir; returns the key, or null without a US week. */
export function writeReport(dataDir: string, outDir: string, key?: string): string | null {
  const input = loadInput(dataDir, key);
  const rep = buildReport(input);
  if (!rep) return null;
  mkdirSync(outDir, { recursive: true });
  writeFileSync(join(outDir, `${rep.key}.json`), JSON.stringify(rep));
  writeFileSync(join(outDir, "report.json"), JSON.stringify(rep));
  writeFileSync(join(outDir, `${rep.key}.html`), renderHtml(rep, input.regions.find((r) => r.region === "us")?.iconBase));
  return rep.key;
}

/** Whether publishing is switched on: the switch file exists (repository root by default). */
export const publishOn = (switchFile: string): boolean => existsSync(switchFile);

/** Upload the newest page in outDir to R2; only with the switch file and the R2_* settings. Returns what it did. */
export async function publish(outDir: string, key: string, switchFile: string, env: NodeJS.ProcessEnv = process.env): Promise<string> {
  if (!publishOn(switchFile)) return `not published: ${SWITCH_FILE} is off (no switch file at ${switchFile})`;
  const cfg = r2ConfigFromEnv(env);
  if (!cfg) return "not published: R2 is not configured";
  const html = readFileSync(join(outDir, `${key}.html`));
  const json = readFileSync(join(outDir, `${key}.json`));
  const cache = { "Cache-Control": "public, max-age=300" };
  await putObject(cfg, `${R2_DIR}${key}.html`, html, { "Content-Type": "text/html; charset=utf-8", ...cache });
  await putObject(cfg, `${R2_DIR}${key}.json`, json, { "Content-Type": "application/json", ...cache });
  const latest = { key, html: `${PUBLIC_BASE}${R2_DIR}${key}.html`, json: `${PUBLIC_BASE}${R2_DIR}${key}.json` };
  await putObject(cfg, `${R2_DIR}latest.json`, Buffer.from(JSON.stringify(latest)), { "Content-Type": "application/json", ...cache });
  return `published ${latest.html}`;
}

async function main(argv: string[]): Promise<number> {
  const [cmd, ...rest] = argv;
  const flag = (name: string) => {
    const i = rest.indexOf(name);
    return i >= 0 ? rest.splice(i, 2)[1] : undefined;
  };
  const key = flag("--key");
  const root = resolve(dirname(fileURLToPath(import.meta.url)), "..");
  const switchFile = flag("--switch") ?? join(root, SWITCH_FILE);
  if (cmd === "fetch" && rest.length === 2) return (await fetchInput(rest[0]!, rest[1]!, key), 0);
  if (cmd === "build" && rest.length === 2) {
    const k = writeReport(rest[0]!, rest[1]!, key);
    console.log(k ? `weekly report ${k}: ${join(rest[1]!, `${k}.html`)}` : "no US weekly recap: no report");
    return k ? 0 : 1;
  }
  if (cmd === "publish" && rest.length === 1) {
    const k = key ?? readJsonIf<Report>(join(rest[0]!, "report.json"))?.key;
    if (!k) return (console.log("publish: --key is required"), 1);
    console.log(await publish(rest[0]!, k, switchFile));
    return 0;
  }
  console.log("usage: weekly-report.ts fetch <baseUrl> <dataDir> [--key K] | build <dataDir> <outDir> [--key K] | publish <outDir> [--key K] [--switch file]");
  return 2;
}

if (process.argv[1] && resolve(process.argv[1]) === fileURLToPath(import.meta.url)) {
  main(process.argv.slice(2)).then((code) => process.exit(code), (e) => (console.error(e), process.exit(1)));
}
