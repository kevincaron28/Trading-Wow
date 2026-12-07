import { REALM_GROUPS, REGION_LABELS, realmGroupsOf, setState, useStore, type Faction } from "../app/store";
import type { Region } from "../data/live";
import { t } from "../lib/i18n";
import { useMeta } from "./data";

/**
 * Region, realm group and faction of the auction house shown everywhere (the house sheet and the first-run picker).
 * A region appears once its prices are published (meta.json `regions`); with the US alone there is no region row.
 */
export function HousePicker({ shortFactions = false }: { shortFactions?: boolean }) {
  const s = useStore();
  const meta = useMeta();
  const regions: Region[] = meta.data?.regions ?? ["us"];
  const shown = regions.includes(s.region) ? regions : [s.region, ...regions];
  const pickRegion = (region: Region) =>
    setState((st) => ({ region, realm: realmGroupsOf(region).some((g) => g.id === st.realm) ? st.realm : REALM_GROUPS[0]!.id }));
  return (
    <>
      {shown.length > 1 ? (
        <>
          <p class="sheet-label">{t(s.lang, "region")}</p>
          <div class="seg">
            {shown.map((r) => (
              <button type="button" class={r === s.region ? "on" : ""} aria-pressed={r === s.region} onClick={() => pickRegion(r)}>
                {REGION_LABELS[r][s.lang]}
              </button>
            ))}
          </div>
          <p class="small muted">{t(s.lang, "regionHint")}</p>
        </>
      ) : (
        <p class="small muted">{t(s.lang, "usOnly")}</p>
      )}
      <p class="sheet-label">{t(s.lang, "realm")}</p>
      <div class="seg">
        {realmGroupsOf(s.region).map((r) => (
          <button type="button" class={r.id === s.realm ? "on" : ""} aria-pressed={r.id === s.realm} onClick={() => setState({ realm: r.id })}>
            {r.label[s.lang]}
          </button>
        ))}
      </div>
      <p class="sheet-label">{t(s.lang, "faction")}</p>
      <div class="seg">
        {(["alliance", "horde", "blackwater"] as Faction[]).map((f) => (
          <button type="button" class={f === s.faction ? `on ${f}` : f} aria-pressed={f === s.faction} onClick={() => setState({ faction: f })}>
            {t(s.lang, shortFactions && f === "blackwater" ? "blackwaterShort" : f)}
          </button>
        ))}
      </div>
    </>
  );
}
