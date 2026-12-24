# GoldCandle Weekly: going live

The show builds itself every Tuesday from noon Toronto (`.github/workflows/goldcandle-podcast.yml`, on main).
`goldcandle-podcast-start.yml` starts it on the collector's signal (two or three times an hour) once the US reset recap is out, because
GitHub's own crons lag by hours in this repository. It reads the recap with Grix, Zip, Fenwick and Mags, mixes the MP3 at -16 LUFS, makes the
3000 px cover, and checks everything the way Apple and Spotify will (`media/podcast_publish.py --check`). Until posting is
switched on, nothing is uploaded to the feed: each run leaves its episode on the `podcast-previews` branch (`episode/`)
and as a run artifact, for review.

## Already done
- **Voices:** Kevin's Dec 22 picks, locked in `media/voices.py`: Grix C, Mags C and Fenwick C (Qwen3-TTS clones of the
  samples he heard) and Zip A (Kokoro). A line the Qwen voice can't read falls back to that goblin's Kokoro voice.
- **Feed email:** kcaronprojects@gmail.com (Kevin, Dec 22). It is printed in the feed for anyone to read, and Spotify,
  Amazon and YouTube send their one-time ownership code there.
- **Name, day, hosting:** "GoldCandle Weekly", Tuesday noon Toronto, our own free feed on R2 at
  `https://data.kcaron.top/podcast/feed.xml`.
- **Checks every run:** MP3 at 44.1 kHz, 128 kbps, -16 LUFS within 1 LU, true peak at most -1 dBTP; cover 3000 x 3000
  RGB JPEG; feed with title, description, language, link, itunes:image, category (Leisure > Video Games), explicit
  (false), author, owner email, and per episode a title (without the show's name, as Apple asks), guid, date, duration
  and an https `audio/mpeg` enclosure with its length; descriptions cut to 4,000 characters, with no `<` or `>` (YouTube
  refuses them). A failed check stops the run before any upload.
- **Safe feed updates:** the episode list is read straight from R2, and a failed read stops the publish, so an old
  episode can never drop out of the feed. A rebuilt week keeps its first date and guid (apps don't show it twice) and
  gets a new file name (no app keeps the old audio). Each MP3 is uploaded as `audio/mpeg`; after the upload the run
  checks that it answers a byte range with `206` (Apple needs this; R2's public address does it).

## Kevin's steps
1. **Listen to the sample** (project files, `goldcandle-roadmap-2026-12-23/podcast-live/`) and say yes, or what to change.
2. **Say "turn the podcast on".** Claude adds the empty switch file `GOLDCANDLE_PODCAST_AUTOPOST` at the repository root
   (deleting it turns posting off again). The next Tuesday run puts the episode, cover and feed on data.kcaron.top. To
   go out before Tuesday, Claude starts one run on main after the switch is in.
3. **Spotify, once, after the first episode is in the feed** (about 5 minutes, phone or computer): creators.spotify.com
   > log in > "Find an existing show" > "Somewhere else" > paste `https://data.kcaron.top/podcast/feed.xml` > Spotify
   emails an 8-digit code to kcaronprojects@gmail.com > paste it > accept Spotify's terms. New episodes then appear on
   Spotify by themselves.

That is all Spotify needs. The rest is optional, each once, and free:

| Service | Steps | Then |
|---|---|---|
| Apple Podcasts | podcastsconnect.apple.com with an Apple ID > "+" > New show > "Add a show with an RSS feed" > paste the feed address > submit | Apple reviews the show once (a few days). Overcast, Castro and most other apps find shows through Apple. |
| YouTube (open in Canada) | YouTube Studio on the GoldCandle channel > Content > Podcasts > the podcast's Details > "Connect to RSS feed" > code sent to the feed email > Verify. Set the start date to the first episode | Episodes upload as private until "Default RSS video visibility" is set to Public on the podcast's details page |
| Amazon Music / Audible | podcasters.amazon.com > Add or claim a podcast > feed address > code sent to the feed email | Automatic |
| Pocket Casts | pocketcasts.com/submit > paste the feed address | Automatic |

Opening an account and accepting each service's terms are Kevin's; Claude can't do those for him.

## Semaine en Or, the French show
Its own podcast (Kevin, Dec 24: "we create podcast in french and english two shows"): `media/podcast_fr.py`, Grix and Mags in
Québécois, from the same weekly recap, in its own words. Feed `https://data.kcaron.top/podcast-fr/feed.xml`, cover and
episodes in `podcast-fr/` on R2, language `fr-ca`, same feed email. It runs Wednesday from 5 AM Toronto
(`goldcandle-podcast-fr.yml`), the morning the French video goes out. **Off** until Kevin has heard an episode and says yes:
Claude then adds the switch file `GOLDCANDLE_PODCAST_FR_AUTOPOST`. After its first episode it is submitted to Spotify once,
as a second show, with the same steps as above and its own feed address.
- Every line is heard back by a French speech recogniser and read again when words blur; `heard.json` lists what it heard.
- It never falls back to another accent: without the Québécois voices the run stops and nothing is posted.

## What it costs
Nothing. The MP3s and feed live in the Cloudflare R2 storage that already serves data.kcaron.top (free tier: 10 GB
stored, downloads free; one episode is about 7 to 10 MB, a year about 0.5 GB). Spotify for Creators, Apple Podcasts
Connect and YouTube are free.

## If something goes wrong
- A run that fails a check posts nothing, and the run names the check (for example the loudness).
- Posting off: delete `GOLDCANDLE_PODCAST_AUTOPOST`. Episodes already in the feed stay up.
- Rebuild a week by hand: Actions > "GoldCandle Weekly podcast" > Run workflow on main, with the week's date as key.
