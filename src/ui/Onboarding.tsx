import { useEffect, useState } from "preact/hooks";
import { LANGS, LANG_NAMES, t, type Lang, type MessageKey } from "../lib/i18n";
import { setState, useStore } from "../app/store";
import { HousePicker } from "./HousePicker";
import { onBack } from "../app/back";
import { Grix, Icon } from "./parts";

export const TOUR_STEPS = 4;

const TABS: { icon: string; text: MessageKey }[] = [
  { icon: "pulse", text: "tourMarket" },
  { icon: "list", text: "tourWatchlist" },
  { icon: "chart", text: "tourChart" },
  { icon: "explore", text: "tourExplore" },
];

/**
 * First-run walkthrough, shown once (Help & FAQ can show it again): language, auction house, the screens, then alerts
 * and what the numbers mean. Android Back goes one step back.
 */
export function Onboarding() {
  const s = useStore();
  const [step, setStep] = useState(0);
  useEffect(() => (step > 0 ? onBack(() => setStep(step - 1)) : undefined), [step]);
  const done = () => setState({ onboarded: true });
  const last = step === TOUR_STEPS - 1;
  return (
    <div class="overlay onboarding" role="dialog" aria-modal="true" aria-labelledby="welcome-title">
      <div class="onboarding-body">
        {!last && <button type="button" class="link-btn onboarding-skip" onClick={done}>{t(s.lang, "skip")}</button>}
        {step === 0 && (
          <>
            <Grix mood="hello" size={148} />
            <h1 id="welcome-title">{t(s.lang, "welcomeTitle")}</h1>
            <p>{t(s.lang, "grixHello")}</p>
            <p>{t(s.lang, "welcomeText")}</p>
            <label class="field">
              <select aria-label={t(s.lang, "language")} value={s.lang} onChange={(e) => setState({ lang: (e.target as HTMLSelectElement).value as Lang })}>
                {LANGS.map((l) => <option value={l}>{LANG_NAMES[l]}</option>)}
              </select>
            </label>
          </>
        )}
        {step === 1 && (
          <>
            <h1 id="welcome-title">{t(s.lang, "welcomeHouse")}</h1>
            <HousePicker shortFactions />
          </>
        )}
        {step === 2 && (
          <>
            <h1 id="welcome-title">{t(s.lang, "tourTitle")}</h1>
            <ul class="tour-list">
              {TABS.map((tab) => (
                <li key={tab.icon}><Icon name={tab.icon} size={26} /><span>{t(s.lang, tab.text)}</span></li>
              ))}
            </ul>
          </>
        )}
        {step === 3 && (
          <>
            <h1 id="welcome-title">{t(s.lang, "tourAlertsTitle")}</h1>
            <ul class="tour-list">
              <li><Icon name="bell" size={26} /><span>{t(s.lang, "tourAlerts")}</span></li>
              <li><Icon name="menu" size={26} /><span>{t(s.lang, "tourHelp")}</span></li>
            </ul>
            <ul class="onboarding-notes">
              <li>{t(s.lang, "welcomeNote1")}</li>
              <li>{t(s.lang, "welcomeNote2")}</li>
            </ul>
          </>
        )}

        <div class="tour-dots" role="img" aria-label={t(s.lang, "stepOf").replace("{n}", String(step + 1)).replace("{total}", String(TOUR_STEPS))}>
          {Array.from({ length: TOUR_STEPS }, (_, i) => <i key={i} class={i === step ? "on" : ""} />)}
        </div>
        <div class="tour-buttons">
          {step > 0 && <button type="button" class="btn ghost" onClick={() => setStep(step - 1)}>{t(s.lang, "back")}</button>}
          <button type="button" class="btn" onClick={() => (last ? done() : setStep(step + 1))}>{t(s.lang, last ? "start" : "next")}</button>
        </div>
      </div>
    </div>
  );
}
