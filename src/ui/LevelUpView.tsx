import "./levelup.css";
import { useEffect, useMemo, useState } from "preact/hooks";
import { NO_CHOICES, loadLevelSettings, saveLevelSettings, skillInput, type LevelChoices, type LevelSettings } from "../app/levelup";
import { RECIPE_MERCHANTS } from "../data/recipeMerchants";
import { houseId, openChart, setState, useStore } from "../app/store";
import { PROFESSIONS } from "../lib/crafting";
import { itemLang, loc, localeOf, t } from "../lib/i18n";
import { lt, type LevelText } from "../lib/lang/levelup";
import { MINING, addonList, houseBack, listByDay, parseLeveling, planLevels, shoppingList, type BuyRow, type LevelBackup, type LevelFile, type LevelPlan, type LevelRecipe, type LevelStep, type RecipeBuy, type RecipeChoice, ranksOf, trainStops, type Rank } from "../lib/leveling";
import { GATHER_TOOLS, type Habitat } from "../data/gathering";
import { PRIMARY_PROFESSIONS, SECONDARY_PROFESSIONS, gatherGuide, isGathering, skinnableLevel, type GuideStep } from "../lib/gathering";
import { formatMoney } from "../lib/money";
import { houseCut, salesPerDay } from "../lib/quotes";
import { useAsync, useCatalog, useHistories, useMeta, useQuotes, useRecipes } from "./data";
import { Icon, ItemIcon, Loading, Money } from "./parts";

let filePromise: Promise<LevelRecipe[]> | null = null;
/** Skill colors and recipe sources (shipped with the app, loaded with this view). */
function useLeveling() {
  filePromise ??= import("../data/leveling.json?raw").then((m) => parseLeveling(JSON.parse(m.default) as LevelFile));
  filePromise.catch(() => (filePromise = null));
  return useAsync(() => filePromise!, "leveling");
}

const without = (list: readonly number[], id: number): number[] => list.filter((x) => x !== id);

/**
 * Level up calculator (26 Dec 2026, ROADMAP item 51): Explore > Markets > Level up. The route, the backup crafts and the
 * list come from src/lib/leveling.ts; this view keeps what the player picks and shows what is estimated or not known.
 * Mining, Herbalism, Skinning and Fishing get a guide of what to gather and where (src/lib/gathering.ts); Mining can also
 * smelt bought ore where that gives points.
 */
export function LevelUpView() {
  const s = useStore();
  const lang = s.lang;
  const x = (key: LevelText, values?: Record<string, string | number>) => lt(lang, key, values);
  const house = houseId(s);
  const quotes = useQuotes(house);
  const catalog = useCatalog();
  const meta = useMeta();
  const book = useRecipes();
  const recipes = useLeveling();
  const [settings, setSettingsState] = useState(loadLevelSettings);
  const setSettings = (patch: Partial<LevelSettings>) => setSettingsState((old) => { const next = { ...old, ...patch }; saveLevelSettings(next); return next; });
  const { profession } = settings;
  const mining = profession === MINING;
  // Only a guide: nothing to craft, or a miner who doesn't want to buy ore.
  const guideOnly = isGathering(profession) && !(mining && settings.smelt);
  const mine = settings.by[profession] ?? NO_CHOICES;
  const setMine = (patch: Partial<LevelChoices>) => setSettingsState((old) => {
    const next = { ...old, by: { ...old.by, [old.profession]: { ...(old.by[old.profession] ?? NO_CHOICES), ...patch } } };
    saveLevelSettings(next);
    return next;
  });
  const [open, setOpen] = useState<number | null>(null);
  const [showLeft, setShowLeft] = useState(false);
  useEffect(() => { setOpen(null); setShowLeft(false); }, [profession]);

  const options = useMemo(() => {
    if (!quotes.data || !book.data) return null;
    const q = quotes.data;
    const field = s.priceField;
    return {
      profession, from: mine.from, to: mine.to, choice: settings.choice, make: settings.make, resale: settings.resale,
      price: (id: number) => {
        const row = q.get(id);
        if (!row || !(row.auctions > 0)) return null;
        return settings.prices === "avg7" && row.avg7d > 0 ? row.avg7d : row[field];
      },
      vendor: book.data.vendor,
      // The neutral house serves both factions: no merchant is ruled out there.
      ...(s.faction === "blackwater" ? {} : { side: s.faction }),
      known: new Set(mine.known), skip: new Set(mine.skip), pins: mine.pins, choiceFor: new Map(mine.buy),
    };
  }, [quotes.data, book.data, s.priceField, s.faction, settings]);
  const plan = useMemo(() => (!guideOnly && options && recipes.data ? planLevels(recipes.data, options) : null), [guideOnly, options, recipes.data]);
  const side = s.faction === "blackwater" ? undefined : s.faction;

  // What the crafts nobody needs could bring on the house, and only when that beats a merchant.
  const atHouse = plan ? houseBack(plan.leftovers, (id) => {
    const q = quotes.data?.get(id);
    return q && q.auctions > 0 ? { price: q[s.priceField], perDay: salesPerDay(q) ?? 0 } : null;
  }, houseCut(s.faction)) : 0;

  const itemName = (id: number) => catalog.data?.get(id)?.name[lang] ?? `#${id}`;
  // An enchant has its own name; so does an item the auction houses have never listed.
  const recipeName = (r: LevelRecipe) => catalog.data?.get(r.item)?.name[lang] ?? r.name?.[itemLang(lang)] ?? `#${r.item}`;
  const crafts = (n: number) => (n === 1 ? x("craftOne") : x("crafts", { n: num(n) }));
  const money = (copper: number) => formatMoney(copper, lang);
  const num = (n: number) => n.toLocaleString(localeOf(lang));
  const buyText = (b: RecipeBuy) =>
    b.from === "learned" ? x("start")
      : b.from === "known" ? x("known")
        : b.from === "trainer" ? x("fromTrainer", { n: b.skill })
          : x(b.from === "merchant" ? "fromMerchant" : "fromHouse", { price: money(b.price ?? 0), n: b.skill });

  /** "Sold by Grimtak (Durotar)": the merchants known for a recipe. */
  const seller = (b: RecipeBuy | null) => {
    const m = b?.from === "merchant" && b.item ? RECIPE_MERCHANTS[b.item] : undefined;
    return m ? <p class="muted small">{x("soldBy", { who: m.at.map(([who, zone]) => `${who} (${zone})`).join(", ") })}{m.limited ? ` ${x("limited")}` : ""}</p> : null;
  };

  const swap = (b: LevelBackup) => {
    const clear = mine.pins.filter((p) => p.to <= b.from || p.from >= b.to);
    setMine({ pins: [...clear, { from: b.from, to: b.to, recipe: b.recipe.id }] });
  };
  const know = (id: number, yes: boolean) => setMine({ known: yes ? [...without(mine.known, id), id] : without(mine.known, id), skip: without(mine.skip, id) });
  const skip = (id: number) => { setMine({ skip: [...without(mine.skip, id), id], known: without(mine.known, id), pins: mine.pins.filter((p) => p.recipe !== id) }); setOpen(null); };
  const changed = mine.known.length + mine.skip.length + mine.pins.length + mine.buy.length > 0;

  const chips = <T extends string>(label: LevelText, value: T, all: readonly (readonly [T, LevelText])[], pick: (v: T) => void) => (
    <div class="filter-row" role="group" aria-label={x(label)}>
      <span class="filter-label">{x(label)}</span>
      {all.map(([v, key]) => (
        <button type="button" class={v === value ? "chip on" : "chip"} aria-pressed={v === value} onClick={() => pick(v)}>{x(key)}</button>
      ))}
    </div>
  );
  const SOURCES: readonly (readonly [RecipeChoice, LevelText])[] = [["cheapest", "cheapest"], ["merchant", "merchant"], ["ah", "house"]];

  const step = (st: LevelStep) => {
    const pinned = mine.pins.find((p) => p.recipe === st.recipe.id && p.from < st.to && st.from < p.to);
    const isKnown = mine.known.includes(st.recipe.id);
    const isOpen = open === st.from;
    return (
      <li key={`${st.from}-${st.recipe.id}`} class={`row${isOpen ? " cd-open" : ""}`}>
        <button type="button" class="row-main no-pill" aria-expanded={isOpen} onClick={() => setOpen(isOpen ? null : st.from)}>
          <ItemIcon item={catalog.data?.get(st.recipe.item || st.materials[0]!.id)} meta={meta.data} />
          <span class="row-name">
            <span class={`name q${(st.recipe.item && catalog.data?.get(st.recipe.item)?.quality) || 1}`}>{recipeName(st.recipe)}</span>
            <span class="sub"><b class={`lv-skill ${st.color}`}>{st.from} → {st.to}</b> · {crafts(st.crafts)}</span>
            {st.buy && <span class={`sub lv-wrap${st.buy.from === "ah" || st.buy.from === "merchant" ? " lv-buy" : ""}`}>{buyText(st.buy)}</span>}
          </span>
          <span class="row-price"><Money copper={st.cost} lang={lang} short /></span>
        </button>
        {isOpen && (
          <div class="craft-card cd-detail">
            <ul class="reagents">
              {st.materials.map((m) => (
                <li key={m.id}>
                  <button type="button" class="reagent" onClick={() => openChart(m.id)}>
                    <ItemIcon item={catalog.data?.get(m.id)} meta={meta.data} size={20} />
                    <span class="reagent-name">{m.qty} × {itemName(m.id)}{m.from !== "ah" ? <span class="tag">{m.from === "make" ? x("makeTag") : t(lang, "vendorTag")}</span> : null}</span>
                    <span class="reagent-price"><Money copper={m.unit * m.qty} lang={lang} short /></span>
                  </button>
                </li>
              ))}
            </ul>
            {seller(st.buy)}
            {!st.buy && <p class="muted small">{isKnown ? x("known") : st.recipe.how === "A" ? x("start") : ""}</p>}
            {st.backups.length > 0 && <p class="sheet-label">{x("backups")}</p>}
            {st.backups.map((b) => (
              <div class="lv-backup" key={b.recipe.id}>
                <span class="lv-backup-text">
                  <b>{recipeName(b.recipe)}</b>
                  <span class="muted">{b.extra > 0 ? x("more", { price: money(b.extra) }) : x("same")}{b.to < st.to ? ` · ${x("toSkill", { n: b.to })}` : ""}</span>
                  <span class="muted">{buyText(b.buy)}</span>
                </span>
                <button type="button" class="chip" onClick={() => swap(b)}>{x("use")}</button>
              </div>
            ))}
            {st.recipe.teach.length > 0 && !isKnown && st.recipe.how !== "T" && chips("recipesFrom", new Map(mine.buy).get(st.recipe.id) ?? settings.choice, SOURCES, (v) => setMine({ buy: [...mine.buy.filter(([id]) => id !== st.recipe.id), [st.recipe.id, v]] }))}
            <div class="lv-actions">
              {pinned && <button type="button" class="chip" onClick={() => setMine({ pins: mine.pins.filter((p) => p !== pinned) })}>{x("undo")}</button>}
              {st.recipe.how !== "A" && <button type="button" class="chip" onClick={() => know(st.recipe.id, !isKnown)}>{x(isKnown ? "dontKnow" : "know")}</button>}
              {!isKnown && <button type="button" class="chip" onClick={() => skip(st.recipe.id)}>{x("cant")}</button>}
              {st.recipe.item > 0 && <button type="button" class="chip" onClick={() => openChart(st.recipe.item)}>{x("chart")}</button>}
            </div>
          </div>
        )}
      </li>
    );
  };

  /** "Shandrina (Ashenvale)": who has a rank's book or quest, on the player's side when that is known. */
  const whoHas = (r: Rank) => (r.who ?? []).filter(([, , of]) => !side || !of || of === side).map(([who, zone]) => `${who} (${zone})`).join(", ");
  const fromTrainer = (r: Rank) => !r.book && !r.quest;
  const stopText = (r: Rank) => {
    if (r.quest) return x("stopQuest", { cap: r.cap, quest: r.quest, who: whoHas(r), level: r.level });
    const price = money(r.cost);
    if (r.book) return `${x("stopBook", { cap: r.cap, item: itemName(r.book), who: whoHas(r), skill: r.skill })}${r.level ? `, ${x("charLevel", { level: r.level })}` : ""} (${price})`;
    return `${r.level ? x("stop", { cap: r.cap, skill: r.skill, level: r.level }) : x("stopNoLevel", { cap: r.cap, skill: r.skill })} (${price})`;
  };

  const HABITAT: Readonly<Record<Habitat, LevelText>> = { open: "hOpen", trees: "hTrees", hills: "hHills", water: "hWater", buildings: "hBuildings", graves: "hGraves", caves: "hCaves" };
  const worth = (id: number) => { const q = quotes.data?.get(id); return q && q.auctions > 0 ? <Money copper={q[s.priceField]} lang={lang} short /> : null; };
  const thing = (id: number, name: string, sub: string) => (
    <li key={`${id}-${sub}`}>
      <button type="button" class="reagent lv-node" onClick={() => openChart(id)}>
        <ItemIcon item={catalog.data?.get(id)} meta={meta.data} size={20} />
        <span class="reagent-name">{name}{sub && <span class="sub">{sub}</span>}</span>
        <span class="reagent-price">{worth(id)}</span>
      </button>
    </li>
  );
  /** One stretch of skill of a gathering guide: where to go, then what gives points there. */
  const guideStep = (g: GuideStep) => (
    <li key={`guide${g.from}`} class="lv-guide">
      <p class="lv-guide-head"><b class="lv-skill">{g.from} → {g.to}</b> <span>{g.zones.join(", ")}</span></p>
      {g.nodes.length > 0 && <ul class="reagents">{g.nodes.map((n) => thing(n.item, itemName(n.item) + (n.vein ? ` (${x(n.vein === "small" ? "veinSmall" : "veinRich")})` : ""), [x("fromSkill", { n: n.min }), n.habitat ? x(HABITAT[n.habitat]) : ""].filter(Boolean).join(" · ")))}</ul>}
      {g.beasts.length > 0 && <ul class="lv-beasts">{g.beasts.map((b) => (
        <li key={`${b.zone}${b.from}`}><b>{b.names.join(", ")}</b><span class="muted">{b.zone} · {x("beastLevel", { from: b.levels[0], to: b.levels[1] })} · {b.from} → {b.to}</span></li>
      ))}</ul>}
      {g.fish && (<>
        {g.fish.cast > 1 && <p class="muted small">{x("cast", { n: g.fish.cast })}</p>}
        {g.fish.sure > 0 && <p class="muted small">{x("sure", { n: g.fish.sure })}</p>}
        {g.fish.lure && <p class="muted small">{x("lure", { item: itemName(g.fish.lure.item), n: g.fish.lure.plus, price: money(g.fish.lure.copper) })}</p>}
        <p class="sheet-label">{x("fishFor")}</p>
        <ul class="reagents">{g.fish.fish.map((id) => thing(id, itemName(id), ""))}</ul>
      </>)}
    </li>
  );
  /** Rows in order of skill, each training stop before the row that crosses its cap. */
  const inOrder = (rows: { at: number; el: preact.JSX.Element }[], stops: readonly Rank[]) => {
    const all = rows.map((r) => ({ ...r, order: 1 }));
    for (const r of stops) {
      const at = Math.max(...rows.filter((x) => x.at <= r.cap).map((x) => x.at));
      all.push({ at: Number.isFinite(at) ? at : r.cap, order: 0, el: <li key={`stop${r.cap}`} class="lv-note"><Icon name="star" size={16} /> <span>{stopText(r)}</span></li> });
    }
    return all.sort((a, b) => a.at - b.at || a.order - b.order).map((r) => r.el);
  };
  const guide = (from: number, to: number) => gatherGuide(profession, from, to, side).map((g) => ({ at: g.from, el: guideStep(g) }));
  /** The route in order: crafts, a stop before each rank's cap, and the points nothing covers (a miner mines those). */
  const route = (p: LevelPlan) => inOrder([
    ...p.steps.map((st) => ({ at: st.from, el: step(st) })),
    ...p.gaps.flatMap((g) => (mining ? guide(g.from, g.to) : [{ at: g.from, el: <li key={`gap${g.from}`} class="lv-note lv-gap">{x("gap", { from: g.from, to: g.to })}</li> }])),
  ], p.stops);
  const tool = GATHER_TOOLS[profession];

  return (
    <div class="levelup">
      <div class="hint">
        <p>{x(guideOnly ? "gatherHint" : "hint")}{guideOnly && profession !== 393 ? ` ${x("worthHint")}` : ""}</p>
        {([["primary", PRIMARY_PROFESSIONS], ["secondary", SECONDARY_PROFESSIONS]] as const).map(([label, list]) => (<>
          <p class="sheet-label">{x(label)}</p>
          <div class="chips small wrap lv-profs" role="tablist" aria-label={x(label)}>
            {list.map((p) => (
              <button type="button" role="tab" data-profession={p} aria-selected={p === profession} class={p === profession ? "chip on" : "chip"} onClick={() => setSettings({ profession: p })}>{loc(PROFESSIONS[p]!, lang)}</button>
            ))}
          </div>
        </>))}
        <div class="lv-range">
          <SkillField label={x("skill")} value={mine.from} lo={1} onChange={(from) => setMine({ from })} />
          <SkillField label={x("goal")} value={mine.to} lo={1} onChange={(to) => setMine({ to })} />
        </div>
        {mining && <label class="toggle lv-toggle"><input type="checkbox" checked={settings.smelt} onChange={(e) => setSettings({ smelt: e.currentTarget.checked })} /> {x("smelt")}</label>}
        {!guideOnly && (<>
          {!mining && chips("recipesFrom", settings.choice, SOURCES, (choice) => setSettings({ choice }))}
          {chips("prices", settings.prices, [["now", "now"], ["avg7", "avg7"]], (prices) => setSettings({ prices }))}
          <label class="toggle lv-toggle"><input type="checkbox" checked={settings.make} onChange={(e) => setSettings({ make: e.currentTarget.checked })} /> {x("make")}</label>
          <label class="toggle lv-toggle"><input type="checkbox" checked={settings.resale} onChange={(e) => setSettings({ resale: e.currentTarget.checked })} /> {x("resale")}</label>
        </>)}
      </div>
      {isGathering(profession) && catalog.data && mine.from < mine.to && (
        <div class="craft-card lv-need">
          <p>{tool ? <><b>{x("need")}</b> {itemName(tool[0])} ({money(tool[1])})</> : x("noTool")}</p>
          {profession === 393 && <p>{x("beastsNow", { n: mine.from, level: skinnableLevel(mine.from) })}</p>}
        </div>
      )}
      {guideOnly ? (!catalog.data ? <Loading text={t(lang, "loading")} /> : mine.from >= mine.to ? <p class="state-msg">{x("none")}</p> : (<>
        <ul class="rows">{inOrder(guide(mine.from, mine.to), trainStops(profession, mine.from, mine.to))}</ul>
        <p class="hint">{x("gatherNote")}</p>
        {trainStops(profession, mine.from, mine.to).some(fromTrainer) && <p class="hint">{x("trainingFull")}</p>}
        <p class="hint">{x("gatherSource")}</p>
      </>)) : !plan || !catalog.data ? <Loading text={t(lang, "loading")} /> : plan.wanted === 0 ? <p class="state-msg">{x("none")}</p> : (<>
        <div class="craft-card lv-total" data-total={plan.total}>
          <p class="sheet-label">{x("spend")}</p>
          <p class="lv-sum"><Money copper={settings.resale ? Math.max(0, plan.total - plan.back) : plan.total} lang={lang} short /></p>
          <dl class="stats">
            <div><dt>{x("materials")}</dt><dd><Money copper={plan.materials} lang={lang} short /></dd></div>
            <div><dt>{x("recipes")}</dt><dd><Money copper={plan.recipes} lang={lang} short /></dd></div>
            {plan.stops.length > 0 && <div><dt>{x("training")}</dt><dd><Money copper={plan.training} lang={lang} short /></dd></div>}
            {settings.resale && <div><dt>{x("merchant")}</dt><dd class="up"><Money copper={-plan.back} lang={lang} short /></dd></div>}
          </dl>
          <p class="muted small"><span class="lv-cap">{crafts(plan.crafts)}</span>. {!settings.resale && plan.back > 0 ? x("back", { price: money(plan.back) }) : ""}</p>
          {plan.back > 0 && atHouse > plan.back * 1.05 && <p class="muted small">{x("backHouse", { price: money(atHouse) })}</p>}
          {plan.trainerRecipes > 0 && <p class="muted small">{x("trainerNote", { n: plan.trainerRecipes })}</p>}
          {plan.stops.some(fromTrainer) && <p class="muted small">{x("trainingFull")}</p>}
        </div>
        <ul class="rows">{route(plan)}</ul>
        <ShoppingCard plan={plan} caps={ranksOf(profession).map((r) => r.cap)} title={loc(PROFESSIONS[profession]!, lang)} house={house} listed={(id) => quotes.data?.get(id)?.listed ?? 0} />
        {plan.leftOut.length > 0 && (
          <div class="craft-card">
            <button type="button" class="lv-fold" aria-expanded={showLeft} onClick={() => setShowLeft(!showLeft)}>
              <span>{x("leftOut", { n: plan.leftOut.length })}</span><Icon name={showLeft ? "chevron" : "chevronRight"} size={18} />
            </button>
            {showLeft && (<>
              <p class="muted small">{x("leftOutHint")}</p>
              <ul class="lv-left">
                {[...plan.leftOut].sort((a, b) => a.recipe.yellow - b.recipe.yellow).map(({ recipe, why }) => (
                  <li key={recipe.id}>
                    <label class="toggle">
                      <input type="checkbox" checked={mine.known.includes(recipe.id)} onChange={(e) => know(recipe.id, e.currentTarget.checked)} />
                      <span>{recipeName(recipe)} <span class="muted">{recipe.learn || "?"}–{recipe.grey}{why === "noPrice" ? ` · ${x("whyNoPrice")}` : why === "skipped" ? ` · ${x("whySkipped")}` : ""}</span></span>
                    </label>
                    {why === "skipped" && <button type="button" class="chip" onClick={() => setMine({ skip: without(mine.skip, recipe.id) })}>{x("allow")}</button>}
                  </li>
                ))}
              </ul>
            </>)}
          </div>
        )}
        {changed && <button type="button" class="btn ghost lv-reset" onClick={() => setMine({ known: [], skip: [], pins: [], buy: [] })}>{x("reset")}</button>}
        <p class="hint">{x("notes")}</p>
        <p class="hint">{x("source")}</p>
        {mining && <p class="hint">{x("gatherNote")} {x("gatherSource")}</p>}
      </>)}
    </div>
  );
}

/** A skill number: typed freely, applied (and kept in range) on Enter or when the field is left. */
function SkillField({ label, value, lo, onChange }: { label: string; value: number; lo: number; onChange: (n: number) => void }) {
  const [text, setText] = useState(String(value));
  useEffect(() => setText(String(value)), [value]);
  const apply = () => { const n = skillInput(text, lo, value); setText(String(n)); if (n !== value) onChange(n); };
  return (
    <label class="field lv-field">
      <span>{label}</span>
      <input type="number" inputMode="numeric" min={lo} max={300} value={text} onInput={(e) => setText(e.currentTarget.value)} onBlur={apply} onKeyDown={(e) => { if (e.key === "Enter") { apply(); e.currentTarget.blur(); } }} />
    </label>
  );
}

/** What to buy for the whole route or up to a training stop: auction house and merchants apart, with the copy for the addon. */
function ShoppingCard({ plan, caps, title, house, listed }: { plan: LevelPlan; caps: number[]; title: string; house: number; listed: (id: number) => number }) {
  const s = useStore();
  const lang = s.lang;
  const catalog = useCatalog();
  const meta = useMeta();
  const [until, setUntil] = useState<number | null>(null);
  const [byDay, setByDay] = useState(false);
  const [note, setNote] = useState<{ text: string; line?: string } | null>(null);
  const x = (key: LevelText, values?: Record<string, string | number>) => lt(lang, key, values);
  const first = plan.steps[0]?.from ?? 1;
  const last = plan.steps[plan.steps.length - 1]?.to ?? 1;
  const stops = caps.filter((cap) => cap > first && cap < last);
  const upTo = until != null && stops.includes(until) ? until : null;
  const rows = useMemo(() => shoppingList(plan, upTo ?? undefined), [plan, upTo]);
  useEffect(() => setNote(null), [rows]);
  if (!rows.length) return null;
  const name = `${title} ${first}-${upTo ?? last}`;
  const line = addonList(name, rows);
  const copy = () => {
    const failed = () => setNote({ text: x("copyFailed"), line: line! });
    try {
      navigator.clipboard.writeText(line!).then(() => setNote({ text: x("copied") }), failed);
    } catch {
      failed();
    }
  };
  const save = () => {
    const id = `custom-${Date.now().toString(36)}`;
    setState((st) => ({ watchlists: [...st.watchlists, { id, name: { en: name, fr: name }, items: rows.map((r) => r.item) }] }));
    setNote({ text: x("saved") });
  };
  const group = (from: "ah" | "merchant") => {
    const part = rows.filter((r) => r.from === from);
    if (!part.length) return null;
    return (<>
      <p class="sheet-label lv-group"><span>{x(from === "ah" ? "house" : "merchant")}</span><Money copper={part.reduce((n, r) => n + r.units * r.unit, 0)} lang={lang} short /></p>
      <ul class="reagents">
        {part.map((r) => (
          <li key={r.item}>
            <button type="button" class="reagent" onClick={() => openChart(r.item)}>
              <ItemIcon item={catalog.data?.get(r.item)} meta={meta.data} size={20} />
              <span class="reagent-name">{r.units.toLocaleString(localeOf(lang))} × {catalog.data?.get(r.item)?.name[lang] ?? `#${r.item}`}{from === "ah" && listed(r.item) < r.units ? <span class="tag lv-few">{x("few", { n: listed(r.item).toLocaleString(localeOf(lang)) })}</span> : null}</span>
              <span class="reagent-price"><Money copper={r.units * r.unit} lang={lang} short /></span>
            </button>
          </li>
        ))}
      </ul>
    </>);
  };
  return (
    <div class="craft-card lv-list">
      <h2>{x("list")}</h2>
      {stops.length > 0 && (
        <div class="filter-row" role="group" aria-label={x("list")}>
          <button type="button" class={upTo == null ? "chip on" : "chip"} aria-pressed={upTo == null} onClick={() => setUntil(null)}>{x("whole")}</button>
          {stops.map((cap) => <button type="button" class={upTo === cap ? "chip on" : "chip"} aria-pressed={upTo === cap} onClick={() => setUntil(cap)}>{x("upTo", { n: cap })}</button>)}
        </div>
      )}
      {group("ah")}
      {group("merchant")}
      {line && <button type="button" class="btn lv-copy" onClick={copy}>{x("copy")}</button>}
      <button type="button" class="btn ghost" onClick={save}>{x("save")}</button>
      {note && <p class="muted small" role="status">{note.text}</p>}
      {note?.line && <textarea class="lv-line" readOnly rows={3} value={note.line} onFocus={(e) => e.currentTarget.select()} />}
      <button type="button" class="lv-fold" aria-expanded={byDay} onClick={() => setByDay(!byDay)}>
        <span>{x("byDay")}</span><Icon name={byDay ? "chevron" : "chevronRight"} size={18} />
      </button>
      {byDay && <ListByDay rows={rows} house={house} />}
    </div>
  );
}

const DAY = 86_400;
/** The same list at each of the last 30 days' prices: a line, the cheapest day and today (opened on request: it reads histories). */
function ListByDay({ rows, house }: { rows: BuyRow[]; house: number }) {
  const s = useStore();
  const lang = s.lang;
  const ids = useMemo(() => rows.filter((r) => r.from === "ah").map((r) => r.item), [rows]);
  const histories = useHistories(house, ids);
  const days = useMemo(() => {
    if (!histories.data) return null;
    const today = Math.floor(Date.now() / 1000 / DAY) * DAY;
    // Recipes are bought once whatever the day: only the materials' prices are compared.
    return listByDay(rows.filter((r) => !r.recipe), new Map([...histories.data].map(([id, h]) => [id, h.daily])), Array.from({ length: 30 }, (_, i) => today - (29 - i) * DAY));
  }, [histories.data, rows]);
  if (!days) return <p class="muted small">{t(lang, "loading")}</p>;
  if (days.length < 3) return <p class="muted small">{lt(lang, "byDayNone")}</p>;
  const low = days.reduce((a, b) => (b.total < a.total ? b : a));
  const high = Math.max(...days.map((d) => d.total));
  const span = Math.max(1, high - low.total);
  const first = days[0]!.time;
  const width = Math.max(1, days[days.length - 1]!.time - first);
  const at = (d: { time: number; total: number }) => [((d.time - first) / width) * 300, 6 + (1 - (d.total - low.total) / span) * 48] as const;
  const date = (time: number) => new Date(time * 1000).toLocaleDateString(localeOf(lang), { month: "short", day: "numeric", timeZone: "UTC" });
  const text = lt(lang, "byDayLow", { date: date(low.time), price: formatMoney(low.total, lang), today: formatMoney(days[days.length - 1]!.total, lang) });
  const [cx, cy] = at(low);
  return (
    <div class="lv-days">
      <svg viewBox="0 0 300 60" preserveAspectRatio="none" role="img" aria-label={text}>
        <polyline points={days.map((d) => at(d).map((n) => n.toFixed(1)).join(",")).join(" ")} fill="none" stroke="var(--accent)" stroke-width="2" stroke-linejoin="round" vector-effect="non-scaling-stroke" />
        <line x1={cx} x2={cx} y1={cy} y2="60" stroke="var(--up)" stroke-width="2" stroke-dasharray="3 3" vector-effect="non-scaling-stroke" />
      </svg>
      <p class="lv-days-ends"><span>{date(first)}</span><span>{date(days[days.length - 1]!.time)}</span></p>
      <p class="muted small">{text}</p>
    </div>
  );
}
