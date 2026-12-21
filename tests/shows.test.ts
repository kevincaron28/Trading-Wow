import { describe, expect, it } from "vitest";
import { CHANNEL_URL, embedUrl, headline, isFresh, latestDaily, parseShows, thumbUrl, watchUrl } from "../src/lib/shows";
import { t } from "../src/lib/i18n";

const FILE = {
  v: 1,
  updated: 1797858000,
  channel: "https://www.youtube.com/@GrixGoldCandle",
  episodes: [
    { id: "33kD1W_GP-o", title: "Raid Prep | Flasks climb before raid night", kind: "raid", show: "Raid Prep", published: 1797642300 },
    { id: "lmo9LBPLGkQ", title: "Gold News | Death Lotus plunges 41% in a day | WoW Forever, Dec 20", kind: "daily", show: "Gold News", published: 1797858000 },
    { id: "abcdefghijk", title: "Price Alert | Black Lotus far above its week", kind: "alert", show: "Price Alert", published: 1797900000 },
    { id: "bad id", title: "Gold News | broken", kind: "daily", show: "Gold News", published: 1797900000 },
    { id: "lmo9LBPLGkQ", title: "duplicate", kind: "daily", show: "Gold News", published: 1 },
    { id: "zzzzzzzzzzz", title: "", kind: "daily", show: "", published: 1797900000 },
    { id: "yyyyyyyyyyy", title: "Something new", kind: "mystery", show: 5, published: 1797800000 },
    null,
  ],
};

describe("shows list", () => {
  it("keeps valid episodes, newest first, without duplicates", () => {
    const f = parseShows(FILE);
    expect(f.episodes.map((e) => e.id)).toEqual(["abcdefghijk", "lmo9LBPLGkQ", "yyyyyyyyyyy", "33kD1W_GP-o"]);
    expect(f.episodes[2]).toEqual({ id: "yyyyyyyyyyy", title: "Something new", kind: "other", show: "", published: 1797800000 });
    expect(f.channel).toBe(CHANNEL_URL);
  });

  it("never throws on a broken or empty file", () => {
    expect(parseShows(null).episodes).toEqual([]);
    expect(parseShows({ episodes: "nope", channel: "https://evil.example/" })).toEqual({ updated: 0, channel: CHANNEL_URL, episodes: [] });
    expect(latestDaily([])).toBeNull();
  });

  it("picks the newest daily show for the home card", () => {
    const f = parseShows(FILE);
    expect(latestDaily(f.episodes)?.id).toBe("lmo9LBPLGkQ");
    // No daily yet: the newest episode of any show.
    expect(latestDaily(f.episodes.filter((e) => e.kind !== "daily"))?.id).toBe("abcdefghijk");
    const daily = latestDaily(f.episodes)!;
    expect(isFresh(daily, daily.published + 3_600)).toBe(true);
    expect(isFresh(daily, daily.published + 90_000)).toBe(false);
  });

  it("drops the show name from the headline", () => {
    const [alert, daily, other] = parseShows(FILE).episodes;
    expect(headline(daily!)).toBe("Death Lotus plunges 41% in a day | WoW Forever, Dec 20");
    expect(headline(alert!)).toBe("Black Lotus far above its week");
    expect(headline(other!)).toBe("Something new");
    const older = (title: string, show: string) => headline({ id: "aaaaaaaaaaa", title, kind: "daily", show, published: 0 });
    expect(older("Truesilver Transformer jumps 99% in a day | WoW Forever Gold News, Dec 20", "Gold News")).toBe("Truesilver Transformer jumps 99% in a day");
    expect(older("WoW Forever: Death Lotus −41% | GoldCandle Daily 2026-12-19", "Gold News")).toBe("Death Lotus −41%");
    expect(older("Gold News", "Gold News")).toBe("Gold News");
  });

  it("plays in YouTube's own embedded player", () => {
    const url = new URL(embedUrl("lmo9LBPLGkQ", "https://localhost"));
    expect(url.origin + url.pathname).toBe("https://www.youtube.com/embed/lmo9LBPLGkQ");
    expect(url.searchParams.get("playsinline")).toBe("1");
    expect(url.searchParams.get("origin")).toBe("https://localhost");
    expect(new URL(embedUrl("lmo9LBPLGkQ", "null")).searchParams.has("origin")).toBe(false);
    expect(watchUrl("lmo9LBPLGkQ")).toBe("https://www.youtube.com/watch?v=lmo9LBPLGkQ");
    expect(thumbUrl("lmo9LBPLGkQ")).toBe("https://i.ytimg.com/vi/lmo9LBPLGkQ/hqdefault.jpg");
  });

  it("names the episode list in every language, and never calls the app beta", () => {
    for (const lang of ["en", "fr", "de", "es", "pt", "it", "ru", "ko", "zh"] as const) {
      expect(t(lang, "showsTitle")).toBeTruthy();
      expect(t(lang, "seeAllEpisodes")).toBeTruthy();
      for (const key of ["showsHint", "showsEmpty", "todaysShow"] as const) expect(t(lang, key).toLowerCase()).not.toContain("beta");
    }
  });
});
