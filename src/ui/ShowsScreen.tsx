import { useEffect } from "preact/hooks";
import { onBack } from "../app/back";
import { setState, useStore } from "../app/store";
import { clearCache } from "../data/live";
import { t, type Lang } from "../lib/i18n";
import { embedUrl, headline, thumbUrl, watchUrl, type Episode } from "../lib/shows";
import { formatDate } from "../lib/time";
import { bumpRefresh, useShows } from "./data";
import { ErrorMsg, Icon, Loading, relativeTime } from "./parts";
import { PullToRefresh } from "./PullToRefresh";

/** "3 h ago" for the last day, then the date. */
export function episodeWhen(e: Episode, lang: Lang): string {
  return Date.now() / 1000 - e.published < 86_400 ? relativeTime(e.published, lang) : formatDate(e.published, lang);
}

/** The show's name, or GoldCandle for a video that names no show. */
export function showName(e: Episode, lang: Lang): string {
  return e.show || t(lang, "showOther");
}

/** A vertical thumbnail: YouTube's picture of a Short is the 9:16 frame in the middle of a 4:3 image, cropped here. */
export function ShowThumb({ id, size = "small" }: { id: string; size?: "small" | "large" }) {
  return (
    <span class={`show-thumb ${size}`} aria-hidden="true">
      <img src={thumbUrl(id)} alt="" loading="lazy" referrerpolicy="no-referrer" />
      <i class="show-play"><Icon name="play" size={size === "large" ? 22 : 16} filled /></i>
    </span>
  );
}

/** YouTube's own player inside the app, so every play counts on YouTube (views, watch time, ads). */
function Player({ episode, lang, onClose }: { episode: Episode; lang: Lang; onClose: () => void }) {
  return (
    <div class="show-player" role="region" aria-label={episode.title}>
      <div class="show-frame">
        <iframe
          key={episode.id}
          src={embedUrl(episode.id, location.origin)}
          title={episode.title}
          allow="autoplay; encrypted-media; picture-in-picture; fullscreen"
          allowFullScreen
          referrerpolicy="strict-origin-when-cross-origin"
        />
      </div>
      <div class="show-player-info">
        <span class="show-kind">{showName(episode, lang)} · {episodeWhen(episode, lang)}</span>
        <b class="show-title">{headline(episode)}</b>
        <div class="show-player-actions">
          <a class="link-btn" href={watchUrl(episode.id)} target="_blank" rel="noopener">{t(lang, "watchOnYoutube")}</a>
          <button type="button" class="link-btn" onClick={onClose}>{t(lang, "close")}</button>
        </div>
      </div>
    </div>
  );
}

/**
 * Every episode, newest first, with the player on top. Not a tab (Kevin, Dec 21: keep the menu as it is): the market
 * overview's show card and its "See all episodes" link open it, and Back returns to the overview.
 */
export function ShowsScreen() {
  const s = useStore();
  const shows = useShows();
  const episodes = shows.data?.file.episodes ?? [];
  const playing = s.showVideo ? episodes.find((e) => e.id === s.showVideo) ?? null : null;
  const close = () => setState({ showVideo: null });
  useEffect(() => (s.showVideo ? onBack(close) : undefined), [s.showVideo]);
  useEffect(() => { if (s.showVideo) document.querySelector(".content")?.scrollTo({ top: 0 }); }, [s.showVideo]);
  const channel = shows.data?.file.channel ?? "https://www.youtube.com/@GrixGoldCandle";
  const refresh = async () => {
    clearCache();
    bumpRefresh();
    await new Promise((r) => setTimeout(r, 700));
  };

  return (
    <section class="screen shows-screen">
      <header class="topbar page-bar">
        <button type="button" class="icon-btn" onClick={() => setState({ tab: "overview", showVideo: null })} aria-label={t(s.lang, "back")}>
          <Icon name="back" />
        </button>
        <h1 class="title">{t(s.lang, "showsTitle")}</h1>
      </header>
      <PullToRefresh onRefresh={refresh}>
        {shows.error && !shows.data ? (
          <ErrorMsg text={t(s.lang, "showsLoadError")} retry={bumpRefresh} retryLabel={t(s.lang, "retry")} />
        ) : !shows.data ? (
          <Loading text={t(s.lang, "loading")} />
        ) : (
          <div class="shows">
            {shows.data.offline && <p class="stale-bar shows-offline" role="status">{t(s.lang, "showsOffline")}</p>}
            {playing && <Player episode={playing} lang={s.lang} onClose={close} />}
            {!playing && <p class="hint">{t(s.lang, "showsHint")}</p>}
            {episodes.length === 0 ? (
              <p class="state-msg">{t(s.lang, "showsEmpty")}</p>
            ) : (
              <ul class="rows show-list">
                {episodes.map((e) => (
                  <li key={e.id} class={`row${e.id === s.showVideo ? " on" : ""}`}>
                    <button
                      type="button"
                      class="row-main show-row"
                      aria-label={t(s.lang, "playShow").replace("{title}", e.title)}
                      aria-current={e.id === s.showVideo ? "true" : undefined}
                      onClick={() => setState({ showVideo: e.id })}
                    >
                      <ShowThumb id={e.id} />
                      <span class="row-name">
                        <span class="show-kind">{showName(e, s.lang)}</span>
                        <span class="show-title">{headline(e)}</span>
                        <span class="sub">{episodeWhen(e, s.lang)}</span>
                      </span>
                    </button>
                  </li>
                ))}
              </ul>
            )}
            <p class="small shows-channel"><a href={channel} target="_blank" rel="noopener">{t(s.lang, "openChannel")}</a></p>
          </div>
        )}
      </PullToRefresh>
    </section>
  );
}
