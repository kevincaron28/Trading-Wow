# Collector on an Oracle VM

The price collector runs once an hour from a systemd timer on Guilded's **Guilded-DB** VM, an Oracle Always Free
micro: 1 GB of memory, 2 CPUs, 45 GB of disk, Ubuntu 24.04, private IP 10.0.0.145, reached through the bot server
168.138.70.194. Before this it ran on GitHub Actions as an hour-long, self-restarting job: a risk under GitHub's terms,
and GitHub skipped its schedules for hours on 19 November. GitHub Actions stays as a manual fallback.

Why this VM: on 23 November 2026 it had 566 MB of memory available and 42 GB of free disk. The bot VM had 292 MB
available and 84% of its disk used. The collector peaks around 400 MB while it rebuilds a house, so the install adds a
2 GB swap file, and the service gets its own memory limit and the lowest CPU and disk priority, so PostgreSQL is never
squeezed. A run takes about one minute.

| File | What |
| --- | --- |
| `deploy/collector/install.sh` | One-time setup, as root: swap file, git, Node 24 (checksum-verified), user `goblin`, `/opt/goblin-ledger/{app,data}`, the env file, systemd units. Safe to run again |
| `deploy/collector/run.sh` | One run: updates the collector code from `main`, then `collector/publish.sh` (collect, indexes, weekly recap, push the `data` branch) |
| `deploy/collector/goblin-collector.service` | The run, as user `goblin`, with the memory and priority limits |
| `deploy/collector/goblin-collector.timer` | :00 and :30 every hour (Blizzard refreshed around :23 until 9 Dec 2026, around :53 since); a stored snapshot is skipped, so one run an hour does the work |
| `/etc/goblin-ledger/collector.env` (server only) | `BNET_CLIENT_ID`, `BNET_CLIENT_SECRET`, `GITHUB_TOKEN`, and the four `R2_*` values once R2 is set up ([R2_DATA.md](R2_DATA.md)); mode 0640 root:goblin, never committed |

## Install (once, after this PR is merged)

Run everything from Git Bash on the owner's PC.

**1. Connect to the DB VM through the bot server.**

```bash
ssh -i ~/.ssh/guilded_oracle -o "ProxyCommand=ssh -i ~/.ssh/guilded_oracle -W %h:%p ubuntu@168.138.70.194" ubuntu@10.0.0.145
```

**2. Run the install script.**

```bash
curl -fsSL https://raw.githubusercontent.com/kevincaron28/Trading-Wow/main/deploy/collector/install.sh -o /tmp/goblin-install.sh
sudo bash /tmp/goblin-install.sh
```

It ends with `fill in /etc/goblin-ledger/collector.env`. Cloning the data branch takes a few minutes.

**3. Fill in the secrets.** Open the file with `sudo nano /etc/goblin-ledger/collector.env`, put the three values
after the `=` signs, then save (Ctrl+O, Enter, Ctrl+X).
- `BNET_CLIENT_ID` and `BNET_CLIENT_SECRET`: the "Goldline Forever" client at
  <https://develop.battle.net/access/clients>. GitHub never shows its saved secrets again, so take them from Battle.net.
- `GITHUB_TOKEN`: <https://github.com/settings/personal-access-tokens/new>, a fine-grained token with repository
  access *Only select repositories: Trading-Wow*, permission *Contents: Read and write*, and an expiry date (put the
  renewal in your calendar).

Never paste these values into a chat, an issue or a commit.

**4. First run by hand, then the timer.**

```bash
sudo systemctl start goblin-collector.service
sudo journalctl -u goblin-collector -n 40 --no-pager
```

The log should end with `published HH:MM UTC`. On the first run, "sold n/a" is normal: the sales estimate needs the
previous hour's snapshot from this VM. Then turn on the timer:

```bash
sudo systemctl enable --now goblin-collector.timer
systemctl list-timers goblin-collector.timer --no-pager
```

**5. Turn off the GitHub schedule.** Once one or two hourly runs have published, open GitHub > Trading-Wow >
Settings > Secrets and variables > Actions > **Variables** > New repository variable: name `COLLECTOR_ON_VM`, value
`true`. From then on:
- "Collect prices" runs only when started by hand (Actions > Collect prices > Run workflow) or by the watchdog.
- Failover (since 10 Dec 2026): when Blizzard's newest refresh is 50 minutes old and not published (both VM runs of the
  hour have had their chance), the watchdog starts "Collect prices" on GitHub Actions, which collects it before Blizzard
  replaces it, so a VM outage leaves no gap. For the app to see it at once, add the VM's four R2 values as repository
  secrets (`R2_ACCOUNT_ID`, `R2_ACCESS_KEY_ID`, `R2_SECRET_ACCESS_KEY`, `R2_BUCKET`), for example from a PC with ssh
  and gh: `ssh <vm> sudo grep '^R2_' /etc/goblin-ledger/collector.env | gh secret set -f - -R kevincaron28/Trading-Wow`.
  Without them the fallback publishes the GitHub copy only, which the app reads once R2 is 3 hours old.
- The watchdog fails, and alerts, when prices are more than 90 minutes behind Blizzard.

## Memory and run order (2 December 2026)

The run outgrew this VM in late November: with 14 days of hourly history, collecting peaked at about 720 MB and the
recaps at about 660 MB, over the service's 450 MB throttle (`MemoryHigh`) and close to its 650 MB stop (`MemoryMax`).
Each step crawled in swap until the 40-minute limit (`TimeoutStartSec`) killed the run, and a killed run published
nothing: no prices from 1 December 18:01 to 2 December. Since then `collector/publish.sh`:
1. collects on a 256 MB heap (about 430 MB in all): the auction list is freed before the history is loaded, and only
   the `h2/` layout is written (`history/` is frozen at its 2 December version and kept, never deleted: every app
   since 0.3.0 reads `h2/`; docs/DATA.md);
2. stops when Blizzard has nothing new (Blizzard refreshes every few hours, not hourly);
3. publishes the prices (GitHub, then R2) before anything else;
4. then runs the indexes (10-minute limit) and the recaps only for houses where one is due (12-minute limit, about
   every 6 hours, after the day ends at 12:00 UTC (13:00 UTC until 21 Dec 2026) and after each weekly reset), and publishes again.

## Sales state and the filled-hours rescale (3 December 2026)

- `state/pending/` holds what a run changes for the next runs (the auction state that sales are counted against, done
  markers). It moves to `state/` right after the prices are published, and a run deletes whatever an earlier run left
  there (that run never published). Nothing to do by hand.
- The first run on this code rescales the market value of the filled hours (`collector/rescale-filled.ts`, docs/DATA.md
  "Filled hours"): look for `rescale 110: ... rows` lines, then `index 110: N reviews priced again` and recaps lines
  with several `daily` keys. `state/rescaled-filled.json` records it; while it exists the step does nothing. The
  queues `state/reprice-indexes.json` and `state/rebuild-recaps.json` empty themselves as each house succeeds. It must
  run before 11 December: the earliest filled hour (27 Nov 04:00 UTC) leaves the 14 days of hourly rows then, and a
  day whose hours are gone keeps its old candle.

## Daily backup and corrupt files (December 2026)

- Once a UTC day, before collecting, `collector/publish.sh` copies the published data and the private `state/` to
  `/opt/goblin-ledger/backups/goldline-data-YYYY-MM-DD.tar.gz` (`collector/backup.sh`; not `.git` nor the frozen
  `history/`). The newest 7 are kept; no copy when less than 2 GB is free; one try a day, at most 4 minutes. The log
  shows `backup: goldline-data-... N MB; 7 kept, M MB in all`. Check the disk with `du -sh /opt/goblin-ledger/backups`
  and `df -h /opt`.
- A data file that does not parse now stops the run (`... is not valid JSON: run stopped, nothing overwritten`) instead
  of being overwritten with only the new hour; the watchdog then reports the stall. Each run starts from the published
  `data` branch, so a restored file must be pushed before the next run. With the timer stopped
  (`sudo systemctl stop goblin-collector.timer`), extract the file from the newest good backup, for example
  `sudo -u goblin tar -xzf /opt/goblin-ledger/backups/goldline-data-YYYY-MM-DD.tar.gz -C /opt/goblin-ledger/data ./h2/113/9.json`,
  commit it into the data checkout and push it to `data` with the collector's token the way `run.sh` does, then start
  the timer again. That file loses the hours since the backup; the others lose nothing.

## Day to day

| Check | Command (on the VM) |
| --- | --- |
| Next and last run | `systemctl list-timers goblin-collector.timer --no-pager` |
| Last run's log | `sudo journalctl -u goblin-collector -n 60 --no-pager` |
| Failed runs today | `sudo journalctl -u goblin-collector --since today -p err --no-pager` |
| Memory | `free -m` |
| Prices age (from anywhere) | `curl -s https://raw.githubusercontent.com/kevincaron28/Trading-Wow/data/meta.json \| head -c 80` |

The collector code updates itself: each run uses the latest `main`. Re-run step 2 only when
`deploy/collector/*.service`, `*.timer` or `install.sh` change.

## Publish an index backfill

The index series rebuilt with method 4 ([INDEXES.md](INDEXES.md)) is published only when asked for: merging the code
publishes nothing. **Run it before 2 December 2026, 02:00 UTC** (21:00 Eastern on 1 December): after that the 14 days of
hourly prices no longer reach our first day, and the script refuses.

On the server, ask for it once:

```bash
sudo -u goblin touch /opt/goblin-ledger/data/state/run-index-backfill
```

The next hourly run (about :30) rebuilds every index, copies the old files to `index/legacy/`, publishes both to the
data branch and R2, and removes the marker. From then on the hourly runs stay on method 4. Check it:

```bash
journalctl -u goblin-collector --since "1 hour ago" | grep -E "index|published|r2"
```

Expected: `wrote 13 files to .../index; 13 old files kept in index/legacy/`, then `index 113: ... method 4`.

- **Undo:** stop the timer, copy `index/legacy/*.json` over `index/` in the data checkout, commit, push the `data`
  branch and run `collector/r2-publish.ts`; then start the timer. The next run continues method 3 from those files.
- **Recaps already written** (`recap/<house>/`) keep the index values of the day they were made: `recaps.ts` writes only
  missing periods. Later recaps and the weekly summary read the new series.
- **Preview without publishing** (any machine with a copy of the `data` branch):
  `node collector/backfill-indexes.ts <data> --out <preview folder>`.
- If the VM is down and GitHub Actions is collecting, the marker cannot be placed there: run the backfill on the VM once
  it is back, or ask for a manual run.

## Heartbeat (dead man's switch)

Since 5 December 2026 (audit S4) every collector run that finishes collecting writes its heartbeat into the published
`status.json` (`collector/extras-status.ts`): `run`, when the run finished (unix seconds), and `snapshot`, the newest
auction house snapshot held. A run with nothing new from Blizzard publishes `status.json` alone (one small amended
commit on `data`, no R2 upload), so `run` moves every hour while the collector is alive, even on nights Blizzard does
not refresh.

Two checks read it (`heartbeatProblem`): the Collector watchdog in this repository, and the outside uptime check in
the Guilded repository (`scripts/external-uptime.mjs goblin`, on GitHub Actions, off Oracle), which reads
`https://raw.githubusercontent.com/kevincaron28/Trading-Wow/data/status.json`. Both alert when no run finished for 3
hours, or the newest snapshot is 12 hours old. A dead VM sends nothing; the silence is the alert.

## Discord recaps

The daily, weekly and monthly recaps are posted to one Discord channel as **Goblin Ledger** (name, icon and footer;
nothing else is named):
- the daily recap every day at about 13:30 UTC (8:30 in Québec in winter, 9:30 in summer);
- the weekly recap after each weekly reset, from reset to reset (the US: Tuesday 15:00 UTC, posted about 15:30 UTC,
  10:30 in Québec in winter, 11:30 in summer; collector/regions.ts WEEKLY_RESET has every region);
- the monthly recap on the 1st.

**How it runs.** After the hourly run that first covers the period's end (12:00 UTC, 13:00 UTC until 21 Dec 2026, or the weekly reset) has published the new recap to R2, the VM starts
GitHub's **Post recap** workflow (`.github/workflows/recap-post.yml`) with a `repository_dispatch` event
(`collector/discord-recap.ts dispatch`). It is an event, not a schedule: GitHub skipped scheduled runs for hours on 19
November. The workflow then:
1. builds the app and opens the recap pages (`recap.html`, `src/recap/`) in headless Chromium (Playwright,
   `scripts/render-recap.mjs`): four 1200 px images drawn with the app's own styles, chart and rows;
2. writes the summary (below) and posts the message with the images (`collector/discord-recap.ts post`).

The VM draws nothing and holds no Discord or AI secret; it only needs its `GITHUB_TOKEN` (Contents: read and write)
to start the workflow.

**The post** (samples in `docs/recap-pages/`):
- A short embed: the title (kind, date, house), a 2 to 3 sentence summary, four numbers (Ledger 100, the biggest
  sector move, raid consumables sold a day, gold traded a day) and two links: the app ("📱 Tester Goblin Ledger
  (Android)" during the closed test, "📱 Goblin Ledger sur Google Play" once public) and "🌐 Ouvrir le marché".
- Four images, shown as one gallery: 1. the market (Ledger 100 chart, sector tiles, most traded), 2. top movers and
  new highs and lows, 3. raid consumables, 4. flips and crafts.
- Labels in French (or English), item names always in English, as players search the auction house.
- Movers and records only list real markets: items selling 10+ a day, 500+ gold traded a day, priced 1 gold or more
  (`MOVER_RULES` in `collector/weekly.ts`).

Each recap is posted once, and counts as posted only when Discord accepted it (since 5 Dec 2026, audit S7): the workflow
names its run `Post recap <house> <kind> <key>`, and on the next runs the VM looks it up (public Actions API). A run
that succeeded moves the recap to `state/discord-posted.json`; a failed run, or one GitHub never started within 2 hours,
is started again, 3 runs at most, then the VM logs `not posted after 3 workflow runs` and leaves it (run it by hand).
Waiting recaps are in `state/discord-pending.json`. A recap more than 12 hours old is never sent (24 hours for weekly,
48 for monthly), so the channel gets no burst after an outage. Monthly recaps are keyed by month (`2026-11`), daily and
weekly ones by day; before 5 Dec the workflow refused month keys, so no monthly recap had ever posted. To post one by
hand: Actions > Post recap > Run workflow, kind `monthly`, key `2026-11`, "Dry run" unticked.

**Settings.**

| Where | Name | What |
| --- | --- | --- |
| GitHub secret | `DISCORD_RECAP_WEBHOOK` | The channel's webhook URL |
| GitHub secret | `RECAP_AI_API_KEY` | Optional: the summary model's key (below) |
| GitHub variable | `RECAP_AI_BASE_URL`, `RECAP_AI_MODEL` | Optional: the summary model (below) |
| GitHub secret | `KCARON_DEPLOY_HOOK` | Optional: the deploy hook of the `kcaron` Cloudflare Pages project. After each post the workflow writes the recap's take in English and French (`collector/site-text.ts`) to the `recap-text` branch and calls the hook, so kcaron.top/goldcandle/recaps/ shows the new recap. Unset: the text is still pushed, the site is not rebuilt |
| GitHub variable | `GOBLIN_LINKS_LIVE` | `1` once the kcaron.top pages are online: the app link goes to the tester page (`https://kcaron.top/fr/goblin-ledger/testers/`, the English one for `en`), item names link to `https://kcaron.top/goblin-ledger/app/?house=113&item=<id>` and "Ouvrir le marché" to `...?house=113&tab=overview`. Unset: the closed test's opt-in page (`https://play.google.com/apps/testing/top.kcaron.goldline`), no market link, item names in plain text |
| GitHub variable | `GOBLIN_APP_URL` | Optional: overrides the app link, for example `https://play.google.com/store/apps/details?id=top.kcaron.goldline` when the app is public (the label becomes "Goblin Ledger sur Google Play") |
| GitHub variable | `GOBLIN_WEB_URL` | Optional: overrides the web app's address |
| GitHub variable | `DISCORD_RECAP_LANG` | Optional: `fr` (default) or `en` |
| VM, `collector.env` | `DISCORD_RECAP_DISPATCH=1` | Start the workflow after each run. Unset: nothing is posted |
| VM, `collector.env` | `DISCORD_RECAP_HOUSES` | Optional: houses to post, comma separated (default `113`, PvP Horde; IDs in `src/app/store.ts`, `REALM_GROUPS`) |
| VM, `collector.env` | `RECAP_DISPATCH_TOKEN` | Optional: a token for the dispatch, if `GITHUB_TOKEN` should not do it (fine-grained, Trading-Wow, Contents: read and write) |

GitHub secrets and variables: Trading-Wow > Settings > Secrets and variables > Actions.

**Owner's steps (once):**
1. Webhook: in the Québec Gold Discord server, gold-making recap channel > **Edit Channel** > **Integrations** >
   **Webhooks** > **New Webhook**, named `Goblin Ledger`. **Copy Webhook URL** and save it as the GitHub secret
   `DISCORD_RECAP_WEBHOOK`. The webhook already made for the VM can be reused: save the same URL.
2. Optional: the AI summary secret and variables (below).
3. Dry run: Actions > **Post recap** > **Run workflow**, key = the latest daily recap's date (in
   `https://data.kcaron.top/recap/113/list.json`), "Dry run" ticked. Open the run's artifact: the four images, the
   message (`*-message.json`) and the summary (`*-summary.json`, with `source`: `ai`, `ai-retry` or `template`).
4. On the VM, add `DISCORD_RECAP_DISPATCH=1` to `/etc/goblin-ledger/collector.env` (`sudo nano`), and remove the
   old `DISCORD_RECAP_WEBHOOK` and `RECAP_AI_*` lines: the VM no longer uses them. No restart: the next run reads it.
5. The next day after 13:30 UTC, check the channel, the run under Actions > Post recap, and the VM log:
   `sudo journalctl -u goblin-collector --since today --no-pager | grep discord` (`workflow started for ...`).

The webhook URL is a secret: anyone who has it can post in the channel. If it leaks, delete the webhook in Discord
and make a new one. It is never printed. To stop the posts, remove `DISCORD_RECAP_DISPATCH` on the VM, or delete the
webhook.

To preview on a PC: `npm run build`, then `node scripts/render-recap.mjs --key <date>` (images in `recap-images/`),
then `node collector/discord-recap.ts post <dataDir> --house 113 --kind daily --key <date> --images recap-images
--dry-run` with the recap's files downloaded into `<dataDir>` (as the workflow does).

## Recap summaries (AI)

Each recap posted to Discord opens with a 2 to 3 sentence market-close summary. The code is in
`collector/recap-ai.ts`; it runs in the Post recap workflow.

- **Without settings** (the default), the summary is the template one: the first three of the app's recap notes.
- **With an AI model**, the model sees only the recap's facts (as JSON) and the reviewed notes in
  `docs/WOW_FOREVER_CONTEXT.md`. It runs at temperature 0.2 and is told to use nothing else, and to keep item names
  in English.
- **Accuracy guard.** Before anything is posted, the code checks the text:
  - every amount of gold, percentage and number must be in the data;
  - a percentage next to an item or index must be that one's own figure;
  - "rose" and "fell" must match the sign of the move;
  - every item named must be one the recap lists;
  - the text must be 2 to 4 sentences, with no links or markup.

  A text that fails is asked for once more. If that also fails, or if the model is down, slow (30 s timeout) or out
  of quota, the template summary is posted instead. An unchecked text is never posted. Item names the recap lists are
  linked to the web app afterwards (when `GOBLIN_WEB_URL` is set).
- **The log** says which path was used: `summary from ai`, `ai-retry` or `template`, with the reasons.
- **Free tier.** Each recap makes one request, two at most when the guard rejects the first text. A 429 or 5xx is
  retried once after a pause. Posting one house uses about 1 to 3 requests a day, which fits the free tier of
  Google's Gemini API.

Settings (GitHub, all three or none): the secret `RECAP_AI_API_KEY` (the Google AI Studio key) and the variables
`RECAP_AI_BASE_URL=https://generativelanguage.googleapis.com/v1beta/openai` and `RECAP_AI_MODEL=gemini-flash-latest`.

`gemini-flash-latest` is Google's alias for its newest Flash model. To pin a model, put its ID instead: the free
models are listed in Google AI Studio under the key's project, under Rate limits. When the model ID is wrong, the log
shows `model answered HTTP 404` and the template is posted.

Keep `docs/WOW_FOREVER_CONTEXT.md` current: it says when the facts were last checked and how to update them. The
model may only use what it lists.

## Troubleshooting

- **No Discord recap:** on the VM, `sudo journalctl -u goblin-collector --since today --no-pager | grep -E 'recaps|discord'` (`workflow started for ...`, or why not: `HTTP 401/403/404` from GitHub means the token cannot start workflows). Then GitHub > Actions > Post recap: `Discord answered HTTP 401` or `404` means the webhook was deleted (make a new one, Discord recaps, step 1). Run it again by hand to post.
- **Where alerts go:** the GitHub email, and the Discord webhook in the repository secret `DISCORD_ALERT_WEBHOOK`, which must be a channel in the owner's K Caron Projects server (Server Settings > Integrations > Webhooks). Alerts never use the recap webhook `DISCORD_RECAP_WEBHOOK`: that channel is in a community server.
- **Collector stalled (watchdog email):** the Collector watchdog workflow asks Blizzard, twice an hour, when it last refreshed house 113, and fails when that refresh is more than 90 minutes old and not published (or when nothing was published for 24 hours). Blizzard's own gaps (every few hours since late November 2026, none some nights) no longer trigger it. Read the log (table above).
  - A warning "GitHub did not hand over ..." in a run that passed: GitHub was briefly unreadable, and that part was not
    checked (`collector/read-data-file.sh` retries, then asks GitHub's API). It is not a collector problem, so no alert;
    the next run checks again within half an hour. "no status.json" now means the file is really not on `data`.
  - `HTTP 401` from Battle.net: the client secret changed; update `collector.env`.
  - `Authentication failed` on push: the GitHub token expired; make a new one (step 3).
  - Killed by the memory limit, or the VM is down: the watchdog already starts "Collect prices" on GitHub (failover);
    start one by hand (Actions > Collect prices > Run workflow) if it did not.
- **Stop collecting on the VM:** `sudo systemctl disable --now goblin-collector.timer`. Then delete the
  `COLLECTOR_ON_VM` variable on GitHub to give the schedule back to GitHub Actions.
- **Remove everything:** stop the timer as above, then
  `sudo rm /etc/systemd/system/goblin-collector.* && sudo systemctl daemon-reload && sudo rm -rf /opt/goblin-ledger /etc/goblin-ledger`.
  The swap file can stay.

## Other regions (EU, KR, TW)

Off by default. To collect Europe too, add `GOBLIN_REGIONS=eu` to `/etc/goblin-ledger/collector.env` (needs the four
`R2_*` values: another region is published to R2 only). `deploy/collector/run.sh` runs the US first, then each region
in its own directory `/opt/goblin-ledger/data-<region>` with what is left of the 40 minutes (at least 5 minutes, at most
10 per region); a region that fails or is skipped never touches the US prices. The first EU run copies the US item
names, then fetches only the items Europe alone sells. More: [R2_DATA.md](R2_DATA.md), "Other regions".

Check it after the first run: `sudo journalctl -u goblin-collector -n 60 --no-pager | grep -E "^eu|house 1"` should end
with `eu: published HH:MM UTC`. The same log names any new ruleset or house Blizzard lists (`new ruleset(s) in eu`,
`house(s) listed ... but not collected`): that is how Hardcore will show up; add its houses to `collector/regions.ts`.
