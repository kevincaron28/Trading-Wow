# GoldCandle Weekly: going live (Kevin's one-time steps)

The show builds itself every Tuesday at noon Toronto (`.github/workflows/goldcandle-podcast.yml`) and stays private until
these steps are done. Opening accounts and accepting each service's terms are Kevin's to do; everything else is ready.

## Before anything is public
1. **Approve the four voices.** Pick one option per goblin from `voice-options/` (Grix, Zip, Mags, Fenwick). The picks go
   into `media/voices.py` for the podcast and the Shorts together.
2. **Choose the public feed email.** It is printed in the feed for anyone to read, and Spotify, Amazon and YouTube send
   their one-time ownership code to it. Suggested: kcaronprojects@gmail.com (the GoldCandle channel's account). Add it as
   the repository variable `PODCAST_EMAIL` (Settings > Secrets and variables > Actions > Variables).
3. **Turn posting on** by adding an empty file `GOLDCANDLE_PODCAST_AUTOPOST` at the repository root (deleting it turns
   posting off again). The next Tuesday run uploads the episode, cover and `https://data.kcaron.top/podcast/feed.xml`.

## Submitting the feed (once each, after the first episode is in the feed)
| Service | Account | Steps | Then |
|---|---|---|---|
| Spotify | Spotify for Creators (free) | Get started > "Find an existing show" > "Somewhere else" > paste the feed address > enter the 8-digit code sent to the feed email | New episodes appear by themselves |
| Apple Podcasts | Apple ID, Apple Podcasts Connect (free) | add a new show by its RSS feed address > submit for review | Apple reviews the show once |
| YouTube | the existing GoldCandle channel | YouTube Studio > Create > New podcast > "Submit RSS feed" > code sent to the feed email. Set the start date to the first podcast episode | Each episode uploads as a still-image video, public by default |
| Amazon Music / Audible | Amazon account | podcasters.amazon.com > Add or claim a podcast > feed address > code sent to the feed email | Automatic |
| Pocket Casts | none | pocketcasts.com/submit > paste the feed address > Public | Automatic |

Most other podcast apps (Overcast, Castro and others) find shows through Apple's directory.

## What it costs
Nothing. The MP3s and feed live in the Cloudflare R2 storage that already serves data.kcaron.top (free tier: 10 GB stored,
downloads free; a year of episodes is about 0.4 GB). Spotify for Creators, Apple Podcasts Connect and YouTube are free.

## Checks before the first public episode
- `curl -I -r 0-99 https://data.kcaron.top/podcast/<episode>.mp3` answers `206` (Apple needs byte ranges).
- The feed passes a podcast validator (for example Podbase or Cast Feed Validator).
- The cover is 3000 x 3000 RGB JPEG (`media/podcast_cover.py`).
