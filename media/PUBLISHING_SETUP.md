# GoldCandle publishing: one click per episode (Kevin's choice, Dec 17 2026)

How it works once the setup below is done:

1. The 3D episode workflow (`goldcandle-studio3d-episode.yml`, on main) renders each daily, weekly, raid and alert
   episode on schedule.
2. When a video is ready, its run stops at the step **publish** and GitHub shows **Review deployments** on the run.
   GitHub emails Kevin and shows it in the GitHub mobile app.
3. Kevin watches the video (branch `studio3d-episodes`, folder `latest/<kind>/`, or the run's artifact), then presses
   **Approve and deploy**. That uploads that exact file (sha256 checked) to YouTube as **private** and to TikTok as
   **private (SELF_ONLY)**. **Reject**, or no answer, posts nothing.
4. Old data is never posted: an alert must be approved within 6 hours, daily and raid within 36 hours, weekly within
   8 days (`media/publish.py`).
5. Kevin makes a video public himself in YouTube Studio / the TikTok app when he's happy with it.

Without the setup nothing posts: the publish step only runs when the variable below is `manual`, and it refuses to
upload unless the run shows Kevin's own approval.

## 0. Create the dedicated GoldCandle accounts (Kevin, about 15 minutes)

Kevin chose dedicated GoldCandle accounts on Dec 17 2026. Names, bios, handle ideas, the profile picture and the
YouTube banner are in `media/channel-kit/` (see its README).

**YouTube channel (a separate channel under your Google account, no new email needed):**
1. On a computer, open https://www.youtube.com/account → **Add or manage your channel(s)** → **Create a channel**.
2. Name: `GoldCandle Market News` → **Create**. (This is a Brand Account channel; you stay its owner.)
3. Open YouTube Studio for the new channel (switch to it from your profile picture) → **Customization**:
   - **Branding**: Picture = `profile-800.png`, Banner image = `youtube-banner.png`.
   - **Basic info**: Handle (pick one from the kit), Description (copy from the kit), add a link to GoldCandle on Google Play.
4. In parts B steps 3 and 6 below, sign in with the same Google account and, when Google asks which account or
   channel, pick **GoldCandle Market News**, not your personal channel. The key then uploads to the new channel only.

**TikTok account (TikTok needs its own new account):**
1. In the TikTok app: **Profile → ≡ menu → Settings and privacy → Switch account → Add account → Sign up**. Use an email
   or phone number that isn't already on another TikTok account.
2. Username: pick one from the kit. **Edit profile**: photo = `profile-800.png`, Name `GoldCandle Market News`,
   Bio from the kit.
3. In part C, log in to developers.tiktok.com and authorize with **this new account**, so posts go there and not to
   your personal TikTok.

## A. GitHub (about 3 minutes)

Repository `kevincaron28/Trading-Wow` → **Settings**:

1. **Environments → New environment** → name `goldcandle-publish` → **Configure environment**.
   - Tick **Required reviewers**, add `kevincaron28`, **Save protection rules**.
   - **Deployment branches and tags** → **Selected branches and tags** → add `main`.
2. In the same environment page, **Environment secrets → Add environment secret**, six secrets (from parts B and C):
   `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`, `YOUTUBE_REFRESH_TOKEN`,
   `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`, `TIKTOK_REFRESH_TOKEN`.
   YouTube alone is fine; TikTok is skipped while its secrets are missing.
3. **Secrets and variables → Actions → Variables → New repository variable**: `GOLDCANDLE_PUBLISH` = `manual`.
   (Remove it, or set `off`, to stop all publishing at once.)

## B. YouTube keys (about 10 minutes)

Sign in with the Google account that owns the new **GoldCandle Market News** channel (part 0).

1. https://console.cloud.google.com → project menu → **New project** → name `GoldCandle Publisher` → Create.
2. **APIs & Services → Library** → search **YouTube Data API v3** → **Enable**.
3. **APIs & Services → OAuth consent screen** (Google Auth Platform): User type **External**, app name
   `GoldCandle Publisher`, your email as support and developer contact. **Data access / Scopes → Add scope**:
   `https://www.googleapis.com/auth/youtube.upload`. **Audience → Publish app** (move it to **In production**;
   in Testing the key stops working after 7 days). Google will say the app is unverified; that's fine for your own
   channel.
4. **Credentials → Create credentials → OAuth client ID** → type **Web application** → under **Authorized redirect
   URIs** add `https://developers.google.com/oauthplayground` → Create. Copy the **Client ID** and **Client secret**.
5. Open https://developers.google.com/oauthplayground → gear icon (top right) → tick **Use your own OAuth
   credentials** → paste the Client ID and secret.
6. Left box **Input your own scopes**: `https://www.googleapis.com/auth/youtube.upload` → **Authorize APIs** → pick
   the Google account, then the **GoldCandle channel** if Google asks which channel → Advanced → continue → Allow.
7. **Exchange authorization code for tokens** → copy the **Refresh token**.
8. Put the three values in GitHub (part A step 2): `YOUTUBE_CLIENT_ID`, `YOUTUBE_CLIENT_SECRET`,
   `YOUTUBE_REFRESH_TOKEN`.

YouTube rule to know: videos uploaded through the API by an **unverified** project stay locked to private until the
project passes YouTube's free API audit (https://support.google.com/youtube/contact/yt_api_form). Private first is
what you picked, so uploads work right away; to make them public you will need that audit (Claude can prepare the
answers).

### Captions on YouTube (optional, one new permission, about 5 minutes; ROADMAP item 24)
Each Short can carry its spoken words as a captions file (better for viewers with the sound off, deaf viewers and search).
`media/publish.py` sends it right after the upload, built from the show's word times (`media/captions.py`). YouTube only
takes captions from a sign-in that has the **youtube.force-ssl** permission; the sign-in from step 6 has `youtube.upload`
only, so until you add it every post logs `YouTube captions skipped: ... youtube.force-ssl` and posts as before.
1. Step 3 again: **Data access / Scopes → Add scope** `https://www.googleapis.com/auth/youtube.force-ssl` → Save.
2. Steps 5 to 7 again, with both scopes in the box, separated by a space:
   `https://www.googleapis.com/auth/youtube.upload https://www.googleapis.com/auth/youtube.force-ssl`
   (Google lists it as "See, edit, and permanently delete your YouTube videos, ratings, comments and captions": it is the
   permission captions need; nothing in the code deletes or edits anything).
3. Replace the GitHub secret `YOUTUBE_REFRESH_TOKEN` with the new refresh token. Client ID and secret stay the same.
To turn captions off at any time: repository variable `GOLDCANDLE_YT_CAPTIONS` = `off`. Each captions upload costs 400 of
the 10,000 free daily API units.

### Playlists, one per show (Dec 23; media/playlists.py)
Every video goes into its show's playlist right after it posts: **Gold News** (the daily market show, with the Price
Alerts and Faction Gap checks), **Week in Gold**, **Raid Prep**, **Blizzard News** and **Semaine en Or** (the French
recap). Adding to a playlist needs the same **youtube.force-ssl** permission as captions, which the sign-in saved on
Dec 23 already has (that run's log: "Captions sign-in saved"; the weekly of Dec 22 then logged "YouTube captions:
uploaded"). Nothing for Kevin to do.
- One-time setup, started by hand: Actions > **GoldCandle YouTube playlists setup** > Run workflow. Leave **apply** off
  for a dry run (reads only: it lists the playlists it would create and each video it would add). Run it again with
  **apply** on: it finds or creates the five public playlists, sorts the videos already on the channel into them, and
  saves their ids as the goldcandle-publish environment variable `GOLDCANDLE_YT_PLAYLISTS` (JSON, show to id). Safe to
  run again: a video is never added twice, and nothing is removed or deleted. If saving the variable fails, the run
  prints the ids; save them as that variable, or commit them as `media/youtube_playlists.json`.
- A playlist made by hand is found by its title (it must start with the show's name, e.g. "Semaine en Or (en français)").
- Without an id or the permission, a video still posts, outside the playlist, and the log says `YouTube playlist skipped:
  ...` with the reason. If that reason is the permission, the one fix is to sign in again with youtube.force-ssl (the
  captions steps above, or workflow GoldCandle YouTube captions sign-in, mode link).
- To stop adding videos to playlists: set the goldcandle-publish variable `GOLDCANDLE_YT_PLAYLISTS` to `off` (the
  environment's value wins over a repository variable of the same name). Each add costs 50 of the 10,000 daily units.

## C. TikTok keys (needs TikTok's app review for anything beyond private)

1. https://developers.tiktok.com → log in with the new **GoldCandle** TikTok account from part 0 → **Manage apps →
   Connect an app** (name `GoldCandle Publisher`, category Entertainment).
2. In the app: add products **Login Kit** and **Content Posting API**; in Content Posting API turn on **Direct Post**.
   Scopes: `user.info.basic`, `video.publish`.
3. **Login Kit → Redirect URI**: `https://kcaron.top/goldcandle/` (any https page you own works).
4. Copy the **Client key** and **Client secret**.
5. Use **Sandbox** first: add your TikTok account as a **target user**, or **Submit for review** for production.
   Until TikTok approves (audits) the app, every post is private (SELF_ONLY), which matches your choice.
6. Get the refresh token. In a browser open (put your client key in place of `CLIENT_KEY`):
   `https://www.tiktok.com/v2/auth/authorize/?client_key=CLIENT_KEY&scope=user.info.basic,video.publish&response_type=code&redirect_uri=https%3A%2F%2Fkcaron.top%2Fgoldcandle%2F&state=gc`
   Allow it. The browser lands on your page; copy the `code=` value from the address bar (up to `&`).
7. In Command Prompt (replace the three values):

   ```
   curl -s -X POST https://open.tiktokapis.com/v2/oauth/token/ -H "Content-Type: application/x-www-form-urlencoded" -d "client_key=CLIENT_KEY&client_secret=CLIENT_SECRET&code=CODE&grant_type=authorization_code&redirect_uri=https%3A%2F%2Fkcaron.top%2Fgoldcandle%2F"
   ```

   Copy `refresh_token` from the answer (valid one year).
8. Put the three values in GitHub (part A step 2): `TIKTOK_CLIENT_KEY`, `TIKTOK_CLIENT_SECRET`,
   `TIKTOK_REFRESH_TOKEN`.

## For the next AI

- Approval flow: job `publish` in `.github/workflows/goldcandle-studio3d-episode.yml` (environment
  `goldcandle-publish`). Guard: the job checks `/actions/runs/<id>/approvals` for an `approved` review by the
  repository owner on that environment and exits without posting otherwise, so an environment without reviewers
  can never post on its own. `media/publish.py` then checks sha256, data age and keys.
- One approval covers every episode waiting in that run (e.g. daily + raid on Tuesday).
- Manual re-publish of any artifact (2D `goldcandle-113-*` or 3D `goldcandle-3d-*`): workflow
  `goldcandle-publish.yml` with the artifact name and its sha256.
- Never set `GOLDCANDLE_AUTOPUBLISH` or make uploads public without Kevin's own message saying so.

## Automatic posting (Dec 18 2026)

On Dec 18 Kevin asked for episodes to go out on their own, with no approval step, breaking news fastest.

- **Switch:** repository variable `GOLDCANDLE_PUBLISH=auto` (`manual` brings back the one-click approval; also add
  kevincaron28 back as required reviewer on the `goldcandle-publish` environment, which auto mode runs without).
- **Who posts what:** since Dec 18 (Kevin: Grix as the host everywhere, one coherent broadcast) the 3D show
  (`goldcandle-studio3d-episode.yml`) posts every kind, breaking-news alerts included, once rendered. Alerts are planned
  first and their frames are spread evenly over the render shards, so an alert is ready roughly 45 to 70 minutes after
  the collector run that found it (the 2D engine took about 20). `GOLDCANDLE_SHOW=2d` hands every kind back to the
  fast 2D engine (`goldcandle-media.yml`), which otherwise posts nothing and no longer renders alerts.
- **Privacy:** `GOLDCANDLE_YT_PRIVACY` (`public` for open posting; YouTube stopped locking unverified API projects to
  private on Nov 2 2026) and `GOLDCANDLE_TIKTOK_PRIVACY`, which must stay `SELF_ONLY` until TikTok audits the app:
  TikTok keeps every post from an unaudited app visible only to the account owner.
- **Guards that stay on in auto mode** (media/publish.py): the uploaded MP4 must match its reviewed sha256, alerts older
  than 6 hours and daily or raid data older than 36 hours are never posted, and each episode posts once.
- **Legal pages** for the TikTok and Google listings: https://kcaron.top/goldcandle/news/terms/ and
  https://kcaron.top/goldcandle/news/privacy/ (repo kevincaron28/kcaron, `site/news-legal.mjs`).

## TikTok inbox drafts (free, one tap to post publicly)
TikTok only lets an unaudited app post privately (SELF_ONLY), and its rules say an app that only posts to
your own accounts won't pass the audit. Until then, set the repository variable `GOLDCANDLE_TIKTOK_MODE`
to `inbox`: each episode is uploaded to the GoldCandle TikTok inbox (scope `video.upload`, no audit
needed). TikTok notifies the account owner, who adds the caption (printed in the run's job summary),
picks who can see it and posts it. `direct` (the default) keeps the private direct post.
The TikTok sign-in must include `video.upload`: run the connect helper again (it now asks for it).


## Tap to post on YouTube (free)

Set the repository variable `GOLDCANDLE_YT_MODE` to `tap`. Each rendered episode then:

1. sends its TikTok inbox draft as before (TikTok's own notification, one tap to post);
2. opens a GitHub issue titled "Ready to post: GoldCandle <kind> <date>", assigned to Kevin and mentioning him,
   so GitHub notifies him (GitHub phone app, e-mail and the github.com dashboard). It holds the title, a link to
   watch the video first and the TikTok caption to paste;
3. waits. **Closing the issue is the tap**: `goldcandle-tap-to-post.yml` uploads that exact video (sha256 checked)
   to YouTube as `GOLDCANDLE_YT_TAP_PRIVACY` (default `public`) and answers on the issue with the link.
   "Close as not planned" posts nothing. Only the repository owner's close counts, and each notice posts once.

The usual freshness limits still apply when the tap comes: daily and raid shows 36 hours, alerts 6 hours, weekly
8 days. `direct` (the default) uploads to YouTube right away with `GOLDCANDLE_YT_PRIVACY`.

## French weekly playlist (Semaine en Or, Dec 23)
The French weekly (media/french.py) posts on the same GoldCandle YouTube channel, YouTube only, and is added to a French
playlist. Two one-time steps, both free:
1. Create a public playlist on the GoldCandle channel (YouTube Studio > Content > Playlists > New playlist), for example
   "Semaine en Or (en français)". Its id is the part after `list=` in its link (it starts with `PL`).
2. Save it as the repository variable `GOLDCANDLE_YT_FR_PLAYLIST` (Settings > Secrets and variables > Actions > Variables),
   or commit a file of that name at the repository root holding the id.
Adding a video to a playlist needs the `youtube` or `youtube.force-ssl` permission on the YouTube sign-in (the same
sign-in that captions need). Without the id or the permission the French video still posts, outside the playlist, and the
job log says why. Nothing French is made or posted until the file `GOLDCANDLE_FRENCH_WEEKLY` is on main.
