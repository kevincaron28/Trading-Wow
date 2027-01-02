# GoldCandle News Broadcast: AI handoff

Read this first, then `media/README.md`. Update this file in every PR that touches `media/` or
`.github/workflows/goldcandle-media.yml`, so the next agent (Claude, ChatGPT or another) can resume
exactly where the last one stopped.

**What to work on next: [`media/ROADMAP.md`](ROADMAP.md)** (Dec 20 review, ordered list, briefs for ChatGPT and Gemini). It replaces "Next steps" at the end of
this file.

## Who's working on what (parallel development)
- **Claude, Jan 2, 2027 (Kevin: "do the show"; ROADMAP P30h):** `studio3d/next_tease.py` draws the "NEXT" tag at y 1398 to 1444, under the ticker, while a story is on that another one follows. Its words come from `WHAT`, by the next card's label (French by `key_label`): a new card needs a line there only if its own label and title read badly, and nothing with a digit is ever shown. `show3d.compose` calls it in two lines; `GOLDCANDLE_NEXT=off` = the show as before. Keep that row free (the subscribe card has it on the sign-off).
- **Claude, Jan 2, 2027 (Kevin: "do the show"; ROADMAP item 49):** `studio3d/more_gestures.py` adds Grix's coin bite (sell calls), Zip's tap at the screen wall and a shrug on a flat index card, planned through `show_emotes.plan` and turned on every other show of a kind (`turn`). The bite is solved at the frame it lands on, from his lips (`bite_poses`), shifted to where his mouth is stillest (`quietest`); its coin is a child of the thumb-tip bone with the flip coin's name, so `coin_check.py` covers it, and `show_stage.py` gives that beat CLOSE instead of TIGHT (`bitten`). Stills: push to `claude/goldcandle-habit*` with `[gestures]` in the commit message. `GOLDCANDLE_MORE_GESTURES=0` = the show as before.
- **Claude, Jan 1, 2027 (Kevin: "More news"; ROADMAP item 23):** `media/more_news.py` decides which Blizzard posts and Wowhead reports get a news Short: one per forum post (key `<UTC day>-w8<last 8 digits of the post id>`; Wowhead's keep `-w<news id>`, player news `-w9...`), for 24 hours after it, at most `MAX_DAY` a day, a change said once (`same`, `told`). `stories()` is the one place for the rules; `python media/wowhead.py due` (the hourly check) and `produce.py` both go through it, and the episodes are still built by `news.post_episode` and `news.wowhead_episode`. `tidy()` leaves one list item per change, so "24 changes are listed" counts changes, not developers' notes. `fit()` picks the changes that touch gold first and as many as fit (`SPEAK`), because `show_script.check` refuses a show that drops one it was given. A forum post kept on one title per day in `show_pick.py` needs its own title: `_say()`. Repository variable `GOLDCANDLE_MORE_NEWS=off` gives back one forum Short a day. Past weeks without posting: workflow `goldcandle-news-replay.yml`. Tests: `media/test_more_news.py`.
- **Claude, Jan 2, 2027 (Kevin: "do the show"; ROADMAP P30i):** `studio3d/countdown.py` draws the corner clock at y 335 to 381, right edge x 880 (the date tag's row, once the tag has gone). It writes a date, never time left, because Shorts are watched days later. The reset is `produce.RESET_WEEKDAY` and `RESET_HOUR` (15:00 UTC: 10 AM ET in winter, 11 AM in summer), events come from `game_events.spans` (Blizzard's dates only). `GOLDCANDLE_COUNTDOWN=off` = the show as before.
- **Claude, Dec 31 (Kevin: "continye roadmap"; ROADMAP G7):** say an index's or a total's move with `produce.moved(c)` (French: `french.direction`), never a direction word and `speech_pct` side by side: a move that shows as 0.0% (`produce.flat`) "barely moved", has a gold "0%" and no arrow. `test_flat_move.py` builds every show from a flat day and refuses "0 percent" and "+0.0%".
- **Claude, Dec 27 (Kevin: "analyse most resent goldcandle videos posted and polish round"; ROADMAP P28a):** a "That is its daily high." is checked against the hours on the card's own line (`market_chart.true_extreme`, called by `produce.add_candles`; `show_verdicts.extreme` asks the same). The sparkline it came from is made of 7-hour middle prices and misses a short peak. PAST JUMPS says each time's own days. `RAID_MOVE` is 5.
- **Claude, Jan 2, 2027 (Kevin: "do the show"; ROADMAP P30j):** the French weekly Short says the English one's stories: lead and call, `other_line` (the biggest move the other way), `board_line` (market and two sectors, produce.sector_board's pick), `tip_line` when it fits, the event last. `show_fr._more_tries` is the order things go in when time is short. Spoken lines are made in `show_fr.py` from the scenes' own figures; the scenes' `voice` still feeds the description and `check()`. A sector needs its French in `french.SECTORS_SAID`. `GOLDCANDLE_FR_MORE=off` = the show of before.
- **Claude, Dec 26 (ROADMAP N6, what was left):** the French weekly carries the week's in-game event: `french.event_scene` (same event and Blizzard dates as the English card, French name from `events.json`, one thing to do from `french.FAITS`, which `podcast_fr.py` shares), always the last scene, and `show_fr.build` says it before the goblin line and shortens it to its dates when time is tight. A new do or date highlight in `events.json` needs its French in `FAITS` (test_french.py fails without it). The long weekly has an "event calendar" chapter with its own cards (`long_weekly.event_card`). `GOLDCANDLE_EVENTS=off` turns all of it off.
- **Claude, Dec 27 (ROADMAP P28d):** a decimal percent under 5 is said as it is on the card (`spoken_money.PCT_EXACT`), a rounded one still lights its row (`broadcast_v2.card_cues`), and the index board's line is a third shorter, which also stops the YouTube description saying the index twice.
- **Claude, Dec 26 (ROADMAP A2, A3):** a price alert can carry two more cards from `media/alert_context.py`: PAST JUMPS (or PAST DROPS), from the item's daily closes in its h64 shard, and SAME RECIPES, from `src/data/recipes.json` and the neighbours' hourly rows. `produce.alert_episode` appends them after MARKET ACTIVITY; `show_script` airs alert scenes by label (price, trail, past jumps, same recipes, sales) and drops the trail first when time is short.
- **Claude, Dec 27 (ROADMAP P28b):** the folded strap always names its item (`goblin_kit.slim_name`: the full label, else the item alone, else on two lines), the hook's question is captioned (`beat["tease"]`, `show3d.tease_words`), and the AI label sits clear of the strip's gold rule.
- **Claude, Dec 27 (ROADMAP P29a):** PAST JUMPS counts the hours of the last week first (`alert_context.week_jumps`, against the same 7-day average as the dashed line on the alert card); only when they hold no earlier jump do the daily closes speak (`past_jumps`).
- **Claude, Dec 26 (ROADMAP F18, two lines of live shows):** automatic runs of `goldcandle-studio3d-show.yml` are in one of two concurrency groups: scheduled shows (daily, weekly, raid, gap, French weekly) or alerts and news (Player News too). `media/show_queue_lines.py` is the one place that says which kind, which signal and which run belongs to which line; the run's title (the dispatch event's name) tells them apart. Anything that reads "the show workflow's runs" must ask it (`of`, `same`), or a news run will be taken for the daily's. `GOLDCANDLE_TWO_LINES=off` = one line as before.
- **Claude, Dec 27 (ROADMAP P28c):** chart words (`line_chart.py`): on a plot under 420 px (the card beside a goblin) the start line's name is short and only drawn where it clears the line, and the latest price keeps its tag alone. Daily, raid and gap charts say "24 HOURS AGO" and "LATEST PRICE": since Dec 25 they end at the show's own hour, not at a day's end. A two-line item name is one size.
- **Claude, Jan 2, 2027 (Kevin: "do the show"; ROADMAP P30e):** the `callback` beat shows yesterday's card beside Grix: `scene["card"]` (`track_record.card`, price line kind `call`), `meta["call"]` in timeline.json (`show3d.call_card`), drawn by `show3d.side_shot`, which the lead story's side chart uses too. The beat stays a `single`, so cameras, moves and timing don't change; without a card, or with the side chart off, the strap is back.
- **Claude, Dec 26 (Kevin: "All five"; ROADMAP G1):** the daily's first beat is `role="callback"` when `media/track_record.py` finds a call to follow up (`ep["yesterday"]`, attached by produce.py); the hook is then the second beat, so look the hook up by role, never as `beats[0]`.
- **Claude, Jan 2, 2027 (Kevin: "do the show"; ROADMAP P30f):** Grix's running score. A daily's plan keeps `show["calls"]` (timeline.json), the last seven calls judged on air, each as the call and its two traced prices; the next daily reads them with the call itself and `track_record.score` judges them all again. A day without a daily: up to four days back (`earlier_calls`); a posted one that can't be read starts the count over, never skips. Strap: `goblin_kit.strap_score`, and that strap doesn't fold.
- **Claude, Dec 27 (ROADMAP P29c):** "That is its daily low." stays only when no hour on the card's line went more than half a percent past it (`market_chart.BEYOND`, was 2%).
- **Claude, Dec 26 (Kevin: "All five"; ROADMAP G4):** `media/retention.py` lays YouTube's audience retention curve over a show's `timeline.json` and writes `retention-log.csv` on the `results` branch: percent still watching as each line starts and ends. It runs inside the daily results log, only on main (its secrets don't open to branches), and never stops the log. Average percent watched was never broken: YouTube's own figures come two to three days late, so the newest rows are always blank.
- **Claude, Dec 26 (Kevin: "some times it moves a couple silver but anchors says twice a gold because of rounding"; ROADMAP G0):** `media/spoken_money.py` rounds a price only when that can't mislead: `say(text, beside)` compares it with the other prices of the line and of the same story's other lines, and `muddled()` ones (same amount once rounded, or a step that sounds clearly off) are said to the silver. `rounded()` is the plain rounding, for `show_script.check()`. `podcast_fr.dits(a, b)` does the same in French: use it whenever a line says two prices.
- **Claude, Dec 28 (ROADMAP P29g):** the INDEX BOARD line says the market and two sectors, the biggest move and the biggest one the other way (`produce.sector_board`); the card keeps every row, and `copy` holds the full line for the video's description (`metadata`).
- **Claude, Dec 24 (Kevin: "make sure shows are not skipped even if they dont start on time"; ROADMAP F22):** an evening show that starts late is still made, past midnight too, with the prices of that moment, until the next of its kind may start (`media/live_day.py` is_open/current; order in `studio3d/show_pick.py` turn). This replaces the end-of-day and 9 PM cutoffs of F21.
- **Claude, Dec 24 (Kevin: "move all three but make sure information doesnt start stalle to long if a show stayts a couple hours without posting after rendering prices because useless"; ROADMAP F21):** from Dec 25 the daily (5:35 PM), raid prep (Tuesday and Friday 2:35 PM) and faction show (Sunday 3:35 PM) start at the Toronto times in `media/live_day.py`, read the newest prices then and post when finished (`release.release_at` never holds them, the night included). `studio3d/show_pick.py` builds the last 24 hours on the runner (`collector/live-day.ts`, via `weekly_early.from_data`) and passes it to `produce.py --live`; the key is the Toronto day, also after midnight UTC. No fresh prices (3 h), no show. `render_resume.py` picks a stopped one up within 2 hours only; `render_watch.py` expects it 3 h 15 after its start. The published daily recap (app, Discord, news ticker, podcast) still ends at 7 AM. The 2D engine (goldcandle-media.yml) still reads the published recap. Tests: `media/test_live_day.py`, `studio3d/test_render_guard.py` EveningShowTests, `tests/live-day.test.ts`.
- **Claude, Dec 28 (ROADMAP P29h):** Shorts skip the spoken hello (`show_script.price_first`; `GOLDCANDLE_HELLO=on` brings it back). The `open` beat and its room shot stay with the hook's question and the guest's name ("Holding some? Stick around. Zip?"); Grix alone after yesterday's call has none. Since Jan 1 (P30b) that is every Short on every day, the French one too: a holiday, the reset and an event's first and last day are named on the date line (`line_bank.day_tag`) and in the goodbye (`day_closes`). Long shows unchanged.
- **Claude, Dec 23 (Kevin: "we should also mention in game wow events? like winter veil etc in episodes when they start when they end important things to do in the event or things not to miss"):** `media/game_events.py` reads the shared calendar `src/data/events.json`, whose events now carry `highlights`: short plain facts from the WoW: Forever part of Blizzard's own post (Winter Veil: news 24315750; kind do / vendor / date, each with its source; nothing from fan sites or from the post's modern-game part). Daily: an optional **IN-GAME EVENT** card on the event's first day, the two days before its last ("Three days left ... it ends Saturday, January second, by Blizzard's dates.") and its last day, with one "do" highlight and, when it holds in the history, the event basket's biggest 24-hour move from latest/113.json (figures only). Weekly Short: the same card with the event's dates for the week the reset opens and one or two highlights. Both are last in produce.py's rank, so the first card cut when long; in the live show Fenwick reads it when he has no other segment (strap EVENT CALENDAR). Podcast: an "event calendar" segment after the newsroom when an event is on that week or starts within 7 days (Fenwick: dates, highlights, the thing not to miss before it ends; Zip reacts; Mags: the basket's 7-day moves), its source in the notes. Every Short also gets a first-day / last-day hello (`line_bank.EVENT_EDGE`, only on Blizzard-sourced spans). Event sentences pass `game_events.line_ok` (show_lines' refusals minus the number-word rule, so dates are said in words, plus no modern-game words, no advice words, no names outside VOCAB and the event's own highlights); talk lines pass `show_lines.vet`. `GOLDCANDLE_EVENTS=off` turns all of it off. The French weekly doesn't carry it yet.
- **Claude, Dec 21 (ROADMAP item 19, "more lively voices"):** the live show's lines get three touches, planned in pure Python by `studio3d/show_delivery.py` (`assign()`, called by `show3d.plan` before the lines are voiced) and performed by `media/voices.perform()`: a big verified move (30%+, `show_script.BIG`, up or down tone only) is read a little quicker, higher and brighter on a rise, slower and lower on a fall (`voices.MOODS`); a short pause (`voices.PAUSE`, 0.45 s, true silence inside so Rhubarb closes the mouth) before the figure of the hook and each desk's first story (2 in a short show, 4 in a long one); one small goblin sound ("Heh heh." Grix, "Ooh!" Zip, "Hrm." Mags, "Ahem." Fenwick) before a verdict, reaction or reply (1 in a short show, 2 in a long one). No words or figures are added. Lip sync stays exact: `perform()` reports where the sound, the pause and the words sit in each clip, `show_delivery.word_times()` times the words around them (captions, chart lights, gestures), and Rhubarb's `dialog.txt` gets what is really said (`b["said"]`, sound included). Short shows are still re-planned from the real clip lengths until they fit 35 s; loudness is still set to -14 LUFS on the mix. `GOLDCANDLE_LIVELY=off` turns it all off (cached lines with no delivery keep their old cache key). Listening check: workflow `goldcandle-lively-voice-preview.yml` (GitHub runners only) runs `studio3d/lively_preview.py` and pushes before/after mp3s and a report to branch `voice-previews`.
- **Claude, Dec 27 (ROADMAP P29b):** on the singles of the anchor at the screen wall (CLOSE_, THREEQ_, TIGHT_ of Zip) the other anchors are hidden from the camera (`show_shots.off_camera`, `clear_singles`, last step of `show_stage.py`): those cameras stand 11 to 30 cm from Grix's ear, which swung through the picture. Shadows and light stay.
- **Claude, Dec 27 (ROADMAP P28e):** on the close shots of the anchor standing at the screen wall (CLOSE_, THREEQ_, TIGHT_ of Zip) the wall's words and bars leave the frame, as they already did behind seated anchors (`show_shots.wall_quiet`; the wall keeps its full light), and `wall_singles` looks `WALL_AIM` (0.26 m, was 0.50) under his head, so the captions pass above his eyes.
- **Claude, Dec 26 (Kevin: "All five"; covers):** `media/title-art/price-alert.png` and `faction-gap.png` give those two shows their own cover, made from the Gold News card's Grix and room plus a bell and coin scales modelled in Blender (`studio3d/cover_props.py`, `cover_cards.py`; bpy from PyPI, free). `title_frame.py` picks them up by name; no code change. Merge on Kevin's word.
- **Claude, Dec 21 (Kevin: "lets do your suggestion for the cooldowns", then "we need more details though on the cards like graph with mats prices and sell price"):** on a day a cooldown craft pays (the collector marks it: recap `cooldowns.best` with worth = 1, 1 gold and 10% over the materials, sells daily; `src/lib/cooldowns.ts`), the daily gets an optional **COOLDOWN PICK** card ranked after TOP CRAFT: the profit per cooldown as the big number, MATERIALS against SELLS FOR (after the cut) as the two bars, the output's sparkline from the recap when it has one, and small print with each material and its unit price ("2× Felcloth at 53s 26c • every 95 h • after the AH cut"); plus one MARKET WIRE line first ("COOLDOWN MOONCLOTH +39g 54s"). When today's TOP CRAFT is that same item, its card takes the bars, line and small print instead and adds "It is also today's best cooldown." Weekly, raid and alerts never. No new layout: the card uses the existing bars/sparkline card. Kevin, Dec 21 ("love both", "should we include the gold a day stat"): the card's small print opens with gold a day (profit per cooldown × 24 ÷ the cooldown's hours) and the pick is the best by gold a day; the live show airs it as Grix's chart story right after the lead (`PAYDAY` in studio3d/show_script.py): in a short show it takes the second story (the index steps aside that day), in a long one it is one story more. Needs recap format 1.6 with materials (Cooldown Crafts PR 263); before that nothing changes.
- **Claude, Dec 28 (ROADMAP P29e):** a desk's lead story shorter than 3.5 s opens straight on its card (`show3d.lead_split` returns 0.0; Loom, 2.9 s, had none on Dec 27). The copies in `gesture_plan.py` and `show_habits.py` still said 4.5 s: all three agree now, and `test_side_chart.py` holds them together.
- **Claude, Dec 21 (Kevin: "for the market index cards and other cards that should use a chart please use one"):** the index cards (MARKET INDEX = GoldCandle 100 in the daily and weekly, RAID PREP INDEX and ALCHEMY MATS = herb index in raid prep) now show a line chart of the index over the recap's own period, one point per published hour, instead of the two bars (`media/index_chart.py`, drawn by `broadcast_v2.index_static`, attached by `produce.add_index_charts`). The points come from `index/113.json` `hourly`, the file the recap took its two figures from (`collector/weekly.ts`); a card gets the chart only when today's file still gives those two figures exactly (first point = start figure, last point = end figure), else it keeps its bars. No interpolation: a gap of more than 3 hours breaks the line. Cards left as they were, for lack of a published series over time: GOLD TRADED, RAID MARKET / RAID CONSUMABLES (two period totals only), FLIP SCORECARD (counts), TOP CRAFT, MARKET ACTIVITY, ALL RULESETS and faction-gap cards (one moment across houses), FLIP OF THE DAY (no line on purpose since Dec 19). Item cards keep their candles or sparklines.
- **Claude, Dec 28 (ROADMAP P29d):** captions write "twenty four" as 24 (`broadcast_v2.display_words`), so "24 hours" stays together and "four hours." never stands alone; the voice is unchanged. Test: `test_broadcast_v2.py`.
- **Claude, Dec 26 (Kevin: "All five"; the question ending):** a one-week test in `media/experiments.json` (`question-ending`, Dec 28 to Jan 3): on every other day Grix's last words ask about his own call ("I'm selling. Are you? Tell me below.", `show_script.ASK`) instead of the subscribe line; the SUBSCRIBE card stays. `media/arms.py` says which version a show gets, for the script and the results log alike. Weekly, faction gap and French shows keep their close. Stop it early: delete the test from the file. If it merges after Dec 28, move the dates first.
- **Claude, Dec 28 (ROADMAP P29f):** the faction Short says the best deal on each side (`MORE_KEEP["gap"]` = 2, its own `MORE_LENGTH`), then one call for both (`show_verdicts` rule `gap_both`; the beat's `covers` keeps the hook's question). Without a deal the other way Blackwater comes second. The show's `house` line drops BLACKWATER when no Blackwater card airs.
- **Claude, Dec 21 (Kevin: "can we add short item description or the in game image/icon for items?"):** every card about one item shows its in-game icon (items.json icon id, from Blizzard's render server at the app's `iconBase`; no icon = the card as before) and one short line beside the label: the game's own kind name and, for a consumable, the first sentence of its tooltip's "Use:" text when it is 48 characters or less (`media/item_info.py`, called from `produce.py` after the candles). Scenes name their item in `item`, `ruleset_item` or `icon_item` (`icon_item` where `item` would also attach candles). Look check: workflow `goldcandle-card-preview.yml` draws a real episode's cards (`media/card_preview.py`) and pushes them to branch `card-previews`.
- **Claude, Dec 21 (Kevin: "yes for cross rulset card"):** the daily now has an **ALL RULESETS** card: one item's Horde market price in the four US rulesets (PvP 113, Normal 114, RP 120, RP-PvP 124), cheapest in gold. `media/rulesets.py` picks the item (passes the daily's rules in all four houses, same-hour snapshots, spread 15%+ today and over the week, every price re-read from `h64/`), `produce.py` adds it as the first optional daily scene (daily word budget 70 -> 85), `broadcast_v2.py` draws it (`rows` layout, a light per spoken price), and `show_script.py` keeps it as Grix's chart story right after the index, as one story more (EARLY). No new data, no extra render. Sample stills/clip: Kevin's project files `goldcandle-ruleset-card-2026-12-21/`.
- **Claude, Dec 22 (Kevin: "more script and maybe ai generated script for free?"; ROADMAP items 45 to 48):** `studio3d/show_lines.py` adds tradeskill asides (picked by the game's own item kind), a guest's tag line after "Thanks, <guest>", Tuesday reset-day hellos and a goblin quip, all from fixed banks, all cut first when a show runs long. Every beat now carries `emote` (a WoW-style emote name for the animation to play; story beats keep `gesture_plan.py`). `show_lines.vet()` is the gate for any new line; `show_script.check()` also runs `show_lines.check_names()`. `studio3d/script_ai.py` lets a free model propose lines for a bank (Ollama or Gemini free tier, neither set up; or lines pasted from a web chat) and keeps only what passes the gate, in a review file. No model runs in the nightly show. Tests: `studio3d/test_show_lines.py`. **Big bank, same day:** `studio3d/line_bank.py` (about 4,700 lines from about 600 parts, one voice per goblin, WoW: Forever lore only) now feeds every banter list in `show_script.py`; `Picker` walks a `line_bank.Walk` in its own order (60 days without a repeat per show kind; hello and sign-off shared across all shows). Edit parts, not lines; `test_line_bank.py` checks the gate, the echo filter and the 60-day walk. **Later the same day:** new parts can come from any free AI chat through `script_ai.py brief/vet --part` into `studio3d/line_parts_extra.json` (guide `media/NEW_LINES.md`); index cards and Darkmoon cards get trade asides; Zip and Mags reply in a Short when it fits (`quick`); cut extras come back when there is room, never instead of a story (`build(..., extras=False)` is the comparison).
- **Claude, Dec 22 (Kevin: "it mentions there are mage buffs but doesnt say what are the actuall buffs, we need better summaries and explanation, while also reducing the amount of wasted air time"; ROADMAP item 50):** news Shorts now say the changes. `media/news.py`: a run of plain percent changes under one heading ("Mage" > "Fireball base damage increased by 13%.", `news.step()`) is one card and one line with every figure ("Mage damage goes up: Pyroblast impact 11 percent, Fire Blast 9, ... and Arcane Wrath 19 percent."), card "Damage up 9% to 19%" / BUFF, plus one hedged line on what it can mean for raids and the auction house (`news.meaning`, class buffs and nerfs only); any other change is Blizzard's whole first sentence (up to 30 words). Posts titled "tuning" get the label CLASS TUNING. A Wowhead class or raid story (`media/wowhead.py`) takes its changes from Blizzard's own staff post (`news.blizzard_post`: Forever tracker, from 36 h before the story to 2 h after, naming the same class or raid), credited in the description; with none, the show says "The exact changes aren't on Blizzard's forums yet." and a raid story names the boss by its place ("the eighth boss of Barrow Deeps"). `studio3d/show_script.py`: the news Short keeps up to 3 changes (`SHORT_KEEP`) and drops the toss, the count reply (the hook already said it) and the "Thanks, Fenwick" line. Before/after check: workflow `goldcandle-script-preview.yml` captures the real sources (`media/source_capture.py`), plans both versions with real Kokoro voices (`studio3d/script_preview.py`, no video) and pushes `report.md` to branch `script-previews`.
- **Claude, Dec 26 (Kevin: "Build player news"; ROADMAP G2):** `media/player_news.py` finds one big player story a day that two news sites report, on days Blizzard is quiet, and tells it in our own words as "Player News" (kind stays `news`, `ep["player_news"]`, key `<day>-w9<8 digits>`; `shows.kind_of` picks the name). `show_pick.player_story` asks for it only when nothing else is due. Until the file GOLDCANDLE_PLAYER_NEWS_AUTOPOST is on main, the publish job uploads nothing and opens a "Ready to post" issue, and `publish.check_approval` refuses it without his OK. Boss counts in `RAID_FACTS` are checked by hand; add a raid only after two sites agree.
- **Claude, Dec 24 (Kevin: "can we group videos ... on the other platforms also like youtube"; ROADMAP N3b):** `media/playlists.py` now also knows the first videos' titles ("... | GoldCandle Daily 2026-12-18"), so the setup workflow can sort the one video it left out. Facebook has the same four English playlists, made by hand in Meta Business Suite; new reels must be sorted there by hand (no API). TikTok and Instagram: not open to our accounts yet, see N3b.
- **Claude, Dec 23 (Kevin: "Build both" on one YouTube playlist per show):** `media/playlists.py` puts every video in its show's playlist: Gold News (daily, plus Price Alert and Faction Gap), Week in Gold, Raid Prep, Blizzard News, Semaine en Or (French, `-fr`). `publish.py` adds each new YouTube upload with playlistItems.insert after captions (`youtube_playlist`, never fails a post; needs youtube or youtube.force-ssl, which the Dec 23 sign-in has). Ids: goldcandle-publish variable `GOLDCANDLE_YT_PLAYLISTS` (JSON show to id, `off` = no playlist step), else `GOLDCANDLE_YT_FR_PLAYLIST` for the French one, else `media/youtube_playlists.json`. Hand-started `goldcandle-youtube-playlists.yml` (dry run unless `apply`) finds or creates the five public playlists, sorts the channel's existing videos (post-once records first, then the show name in the title, then the show hashtag; anything else is listed, never guessed) and saves the ids with GOLDCANDLE_SECRETS_PAT. Tests: `media/test_playlists.py`.
- **Claude, Dec 23 (Kevin: "should we use AI to generate script or ideas to make this polished and professional? (free ai)", then "Start both"):** `studio3d/script_polish.py` is a free AI pass that rewords a show's lines once, at plan time (`show3d.plan`, before any line is voiced). GitHub Models closed on July 30, 2026, so the model is llama.cpp's `llama-server` with Qwen2.5-1.5B-Instruct (Apache-2.0, Q4_K_M, ~1.1 GB) on the plan runner itself (`studio3d/ci/install_ai_polish.sh`, cached); the pass starts the server, asks once and stops it before the voices load (P18). Never sent: the sign-off, Grix's verdict, Blizzard news stories. Hard gate per line (`gate()`): figures unchanged and in order, names as often as before and none added, up/down words kept, a story's fact words and the word beside each figure kept, nothing `show_lines.vet()` refuses, at most +10% words, the whole show no longer, then `show_script.check()`. A line that fails keeps its original; any error, timeout (90 s) or unreadable reply = the original script. Log: `polish.json` in the plan folder and the job summary. Off until repository variable `GOLDCANDLE_AI_POLISH=on`. Real-model check: hand-started workflow `goldcandle-ai-polish-preview.yml` (private artifact, posts nothing). Tests: `studio3d/test_ai_polish.py` (fake model, no network).
- **Claude, Dec 23 (ROADMAP F9, legacy talents and supply):** research note `docs/LEGACY_SUPPLY.md` (gathered-material indexes and class-spell reagents on house 113 since our hourly prices began on Nov 18; Blizzard's own words for Bountiful Harvest and Reagent Economy, no cause claimed) and an optional **GATHERED MATS** card in the daily (`media/gathering.py`): on a day herbs, ore and leather all moved the same way by 5%+ over seven days (`index/113.json`), the three changes plus the leading one's change since Nov 18. Ranked after AFTER THE PATCH; in `show_script.SEGMENT` for Fenwick (Grix reads it when Fenwick already has the ledger). `GOLDCANDLE_GATHERING=off` turns it off. Reagents get no card (thin, cheap, noisy sales). Tests: `media/test_gathering.py`.
- **Claude, Dec 23 (Kevin: "Build both": the weekly as a 5 to 8 minute horizontal YouTube video plus a Short):** `media/long_weekly.py` draws a 1920x1080 2D video over the week's podcast episode (no Blender, no 3D render, about 10 to 20 minutes of one GitHub machine a week): the speaking goblin's framed portrait (stills of our own 3D anchors in `media/assets/anchors/`, backgrounds blurred so no old screen figures show), the crew row, the week's cards on the right (the weekly Short's own verified `broadcast_v2.card_static` cards with their real price and index lines where the podcast reads the same story; every other card is built only from the podcast's spoken sentence, so each figure on screen is said), captions from the podcast's words, W2 segment names on the cards and in the YouTube chapters, the market wire, a title card (Kevin's Week in Gold art, also the 1280x720 thumbnail) and an end card with this week's Short title card. `podcast.py` now writes `timeline.json` (when each line is said); an older episode is timed from its pauses (`align()`). The Short is the existing 3D weekly Short, unchanged (TikTok, Instagram, Facebook, YouTube Shorts). Workflow `goldcandle-long-weekly.yml` runs after the podcast run on main, in its own concurrency group (never the show queue), uploads a private artifact and review stills to `podcast-previews` (`long-weekly/`), and posts on YouTube while the empty switch file `GOLDCANDLE_LONG_WEEKLY` is on main (on since Jan 1, 2027, from the week of Jan 5; repo variable `GOLDCANDLE_LONG_WEEKLY=off` stops building). Tests: `media/test_long_weekly.py`.
- **Claude, Dec 23 (Kevin: "Start both" on "a French weekly recap only, one render a week, posted to a French playlist on the same YouTube channel; no new social accounts"):** **Semaine en Or**, the French weekly Short, behind the switch file `GOLDCANDLE_FRENCH_WEEKLY` (absent = off; env `GOLDCANDLE_FRENCH_WEEKLY=on/off` wins). `media/french.py` builds the episode from the same recap with produce.py's own helpers (same picks, same figures, same optional scenes as the English weekly after its trim; key `<reset>-fr`, file `goldcandle-113-weekly-<reset>-fr`; `produce.py --kind weekly --lang fr`), French number formats (`+81 %`, `4,5 pour cent`, g/s/c kept as in the app), Blizzard's French item names (items.json row[1]), French metadata (YouTube language fr). `studio3d/show_fr.py` is its script (hook, hello, lead, GoldCandle 100 when it fits, one goblin line when it fits, close; no trader calls), with its own French banks gated by `show_fr.vet()` (no digits, number or money words, advice, causes, predictions, later-expansion names) and `check()` tracing every number. `show3d.plan` uses it for an episode with lang fr and speaks it with `voices.py`'s French voices (Kokoro: each goblin's blend + ff_siwis, French phonemes with espeak's switch marks removed; `GOLDCANDLE_FRENCH_VOICE=qwen` tries the Qwen clones; never Piper/flite English); compose draws the fixed screen words in French through `french.tr()` while `french.ACTIVE`. Queue (`show_pick.french_ready`): only 2:00 to 8:30 UTC, only after that week's English weekly is made, only when nothing else is due, until 72 h after the reset; posts at 7 AM Toronto (night hold), the catch-up job lists it. Posting (`publish.py`): YouTube only (TikTok, Instagram, Facebook skipped), refused while the switch is off, added to the playlist `GOLDCANDLE_YT_FR_PLAYLIST` (repo variable, or a file of that name) with playlistItems.insert when the sign-in has the youtube or youtube.force-ssl permission; else posted without a playlist and logged. Its review copy goes to `live/weekly-fr` on studio3d-episodes. Tests: `media/test_french.py`, `studio3d/test_show_fr.py`. Sample: Kevin's project files `goldcandle-roadmap-2026-12-23/french-weekly/`.
- **Claude, Dec 23 (script research; Kevin: "Ideas 1, 2, 3 and 8"; write-up in Kevin's project files `goldcandle-script-research/`):** ideas 2 and 8. News: a list of one kind of change ("spell power coefficient removed") names every thing but no longer reads the old coefficients ("was 0.56"); the card rows keep them (`news.article_scenes`). The price line after a change that already named the item says "It" (`news.add_price`). A news hook that counts the post's changes when the show reads fewer of them says "3 changes from Blizzard, and here's what matters for your gold." (`show_script.hook`). Filler: the alert's second line no longer repeats "seven day average" (says "usual price this week") and no longer ends with "Check the auction house before you trade." (`produce.py`); the ALL RULESETS line names its cheapest and priciest ruleset instead of "four rulesets" (`rulesets.py`).
- **Claude, Dec 23 (script research ideas 1 and 3; Kevin: "Ideas 1, 2, 3 and 8"; write-up in Kevin's project files `goldcandle-script-research/`):** prices are said the way people talk: `media/spoken_money.py` `say()` rounds every line but the hook (10 gold and up to the gold, 2 to 10 gold to the half with "just over"/"almost", 1 to 2 gold exact, under 1 gold to the silver; a decimal percent to the whole one, "about" on the line's first), applied at the end of `show_script._assemble` (`b["written"]` keeps the scene's words). The cards keep exact prices; `broadcast_v2.card_cues` lights a card part when the spoken price is its rounding ("3 and a half gold" is parsed by `spoken_figures`); `show_script.check()` traces a rounded figure to its exact one. `GOLDCANDLE_SPOKEN_ROUND=off` turns it off. Hooks: the figure stays first (ROADMAP item 1) and a short question follows (`show_script.TEASE`, "Got some? Stay for my call.") only when the show airs Grix's verdict on that same story and there is room: it is an extra line, cut before any story (`GOLDCANDLE_HOOK_TEASE=off`). French weekly and the podcast are unchanged.
- **Claude, Dec 23 (Kevin: "review the latest alert video ... no analysis no stats othrr that repeating that one item went up 193% 2 or 3 timed"; ROADMAP A1):** the alert says its percent once, in the hook. `produce.alert_episode`: PRICE WATCH says the price against its usual price this week (no percent); new PRICE TRAIL scene (`produce.alert_trail`, from the same h64 hours the alert is checked on: a day ago, hours in a row 50%+ from the average, week high or low, a 24-hour sparkline; no trail without the hours); MARKET ACTIVITY adds sales against a normal day this week when it stands out ("twice a normal day", note "2x a normal day's sales"). `show_script`: alerts get MORE_LENGTH (40, 48) and keep 3 scenes (trimmed trail first, aired in produce's order); raid prep keeps 3 (index, what raiders bought, the list) and its index line drops the hook's percent; the faction gap's first line says each side's sales a day in place of the repeated percent (`after_hook`). Preview: `studio3d/alert_preview.py` + `goldcandle-alert-preview.yml`.
- **Claude:** production media engine, broadcast-v2, automated episode generation, guarded publishing, and associated workflows. ChatGPT will not change these files or settings.
- **ChatGPT:** Blender anchor and newsroom model only, in draft #128 and stacked draft #131 (`chatgpt/grix-art-v3`); no production merge or publishing before Kevin's visual approval.
- **ChatGPT — V5 completed, private motion rendering (Dec 17):** #131 at a13c164: 163-bone MPFB skeleton, all four fitted assets weighted, 98 face keys retained, 8 head-motion cues, desk and visible hands, 38 speech cues/205 frames. 360×640 still inspected; 103-frame private motion test launched. Shoulder seams and goblin facial art still need refinement. No production changes, approval or publishing. Full handoff at `studio3d/AI_HANDOFF_CHATGPT.md` in #131.
- **ChatGPT — two small art jobs, Dec 18 (Kevin: ChatGPT's limit reset, give it a little work that uses its strengths). Do ONLY these; Claude still owns all code, Blender scripts, workflows, materials and publishing.**
  1. **Grix concept turnaround (guide art only).** Using the current stills in `media/grix-reference/` as the base, draw one image, 2400x1200 PNG, plain dark-navy background: Grix front, three-quarter and side, same pose, same proportions (swept-up pointed ears, slim long nose, sly lopsided grin, gold monocle on his right eye, three gold ear hoops, navy suit, gold-pattern tie). Push it a little further in charm (slightly bigger eyes, warmer grin, cleaner shapes) but keep him recognizably this Grix. Original character: no Blizzard/WoW logos, armor or named characters, and he must not read as Yoda, Dobby or any other famous character. Save as `media/grix-concept/grix-turnaround.png`, plus a 3-line `media/grix-concept/NOTES.md` saying what you changed and why. Claude sculpts toward it.
  2. **Thumbnail backgrounds.** Four 1080x1920 PNGs, no text and no Grix in them (the pipeline adds both), each with clear empty space in the top third for a headline: `media/channel-kit/thumbs/daily.png` (warm gold auction-house glow), `weekly.png` (calmer navy with a gold chart motif), `raid.png` (red-orange raid-night energy), `urgent.png` (breaking-news red with gold edges). Match the GoldCandle navy/gold colours in `media/channel-kit/`. Original art only.
  - Work on a new branch `chatgpt/art-dec18` from `main`, small commits, no force pushes, open a draft PR into `main`. Don't touch `studio3d/`, `.github/`, `media/*.py` or any other file. Claude reviews and merges. Nothing is posted anywhere.
- **Claude (parallel session "motion + set", Dec 18 ~6 AM Toronto; Kevin asked for more sessions in parallel to finish the videos).** Owns: Grix's arm/hand rig use, gestures and idle body motion (breathing, sway), the newsroom set dressing and lighting (warmth, props, depth, materials of set pieces), and the price graphics / lower thirds in `studio3d/episode3d.py` compose. Branch `claude/grix-gestures-newsroom` (based on `studio3d-continue`), small PRs. New code goes in new files so merges stay easy: `studio3d/grix_motion.py` (called from `perform_grix.py` with one line, after the face/head performance), `studio3d/newsroom_dressing.py` (called from `newsroom_grix.py` after `grix_materials.apply`). Does NOT touch the body/face mesh, shape keys, `create_grix_mpfb.py`, `grix_goblin.py`, `grix_materials.py` (Grix rework session) or the visemes/blinks/brows/head in `perform_grix.py` (lip-sync session). Contract with the model rework: gestures are solved from the rig at run time (bone lengths, hand and chin positions are measured, not hard-coded), so a smaller hunched body with visible hands still works; please keep the MPFB bone names `upperarm01/02`, `lowerarm01/02`, `wrist`, `finger1-3..5-3`, `spine01..05`, `clavicle`. **Shipped Dec 18 (PR from `claude/grix-gestures-newsroom`):** `grix_motion.animate()` plans gestures from the timeline: intro = open palms (shrug on a down story) then rubbing hands on an up story; chart stories = rubbing hands (up) or pointing up at the board; sign-off = coin flip from the right palm, then open palms. Breathing, sway and a lean per story run under everything; idle finger taps between gestures. `newsroom_dressing.apply()` warms the set (mahogany panels, amber practicals, an exchange-board wall of lit slots with no figures, hanging lanterns beside his head in the close-up, shelves with coin sacks and potions, copper pipes, brass scale and ledger on the desk). `episode3d.py`: the strap folds into a slim one-line bar above the ticker after 4.2 s so his hands show; chart scenes sit on a softened live frame of the set instead of the flat panel. Look-dev stage 3 (`motion_stills.py`) renders stills at each gesture on a fixed test layout. To tune a gesture, edit `_library()` targets in `grix_motion.py` (fractions of his own arm length and shoulder width).
- **Claude (parallel session "lip sync + face", Dec 18 ~6 AM Toronto; Kevin asked for more sessions in parallel).** Owns Grix's face performance: visemes from Rhubarb, jaw, blinks, brows, eye moves and moods. Branch `claude/grix-face`, small PRs. New files: `studio3d/face_track.py` (pure-Python curves, unit-tested by `test_face_track.py`), `studio3d/grix_face.py` (Blender: measures the rig and keys it), `studio3d/face_lab.py` + `face_compose.py` + workflow `goldcandle-studio3d-face.yml` (pose sheet and before/after close-up clips on branch `studio3d-face-previews`). In `perform_grix.py` it only replaces the mouth/eyes/brows/smile block with one call (`GRIX_FACE=legacy` keeps the Dec 17 driver); head motion, cameras and the motion session's `grix_motion.py` call stay as they are. Contract with the model rework: the driver adapts at run time, so keep the Meta `viseme_*` and ARKit keys on the base mesh and, if possible, the MPFB `jaw` bone with face weights (the jaw bone opens the mouth so the lower teeth and tongue follow; shape keys alone leave them behind) and `eye.L`/`eye.R` bones. Missing keys or bones are logged as `FACE ... keys_missing` and skipped, never fatal. Please don't key `viseme_*`, `jawOpen`, `eyeBlink*`, `brow*`, `mouthSmile/Frown/Stretch/Press*`, `cheekSquint*`, `eyeWide/Squint*` or the `jaw`/`eye.*` bones elsewhere: `grix_face` clears and rewrites those curves. **Status Dec 18 (PR #146):** merged. Face lab runs 1 (Grix v9.1) and 2 (Grix v10, all 52 face keys found, jaw bone 359 face verts + teeth) passed; stills and clips on `studio3d-face-previews`. Grix now opens his mouth with the jaw and teeth (17 degrees at a wide "aa"), closes on M/B/P and F/V, blinks every 2-5 s, lifts brows on numbers and story starts, and shifts mood per scene. Known limits: renders at 15 fps (30 fps would double render time); the sculpted grin still shows through `worried`, so worry reads mostly in the brows. Tuning knobs: `MOODS`/`SHAPES` in `face_track.py`, `JAW_DEG` in `grix_face.py`.
- **Claude (parallel session "scripts + anchor voices", Dec 18 ~11 AM Toronto; Kevin: "make sure we share all the important information, and it polished, can all the anchors have different goblin themed voices?").** Owns the episode scripts in `media/produce.py` (recap/raid/alert scenes, word budgets, sign-offs) and `media/news.py` wording, plus the anchor voices: `media/voices.py`, `media/voice_preview.py`, `media/ci/install_anchor_voices.sh`, workflow `goldcandle-voice-preview.yml`. Branch `claude/goldcandle-voices`, one PR, held until Kevin OKs the voice samples. Touches `render.speak` (new `anchor=` argument, same return values) and passes `anchor=ep.get("anchor")` from `episode3d.plan`; the closing line now comes from `ep["cta"]` (old episode files keep the old line). Lip sync contract: voice effects change pitch and tone only, never timing, so Rhubarb and word timings are unchanged (checked: Rhubarb mouth-cue counts within 4% of the plain voice on all five sample clips). **Sentence shapes (Dec 21, ROADMAP item 38):** each card's line has two or three shapes picked one per day by `produce.shape(key, slot, n)` (daily and weekly cards since PR 230; raid prep, price alert and `news.py` lines since this PR, `news_episode(..., shape=shape)`). Every shape says the same verified figures and has no more words than the first shape; the news opening keeps the words "N changes are listed" that `show_script.news_count` reads. Tests: `media/test_story_shapes.py`.
- Before edits, refresh repository refs and read this section; use small commits, separate branches and no force pushes. Update this status at the start and completion of work. If scope overlaps, coordinate here before making changes.

## Goal (Kevin, Dec 17 2026)
A fully autonomous system that produces a professional-looking GoldCandle market news broadcast for
WoW Forever (US PvP Horde, house 113): every day, every week, for raid nights/raid prep, and urgent or
important broadcasts when market events happen. Vertical 1080x1920 for YouTube Shorts and TikTok.

## Hard rules (do not break)
1. Every number on screen or in narration comes from the live GoldCandle public JSON (`https://data.kcaron.top/`).
   No invented prices, causes, profits or predictions. Wording may be lively ("jumped", "more than doubled")
   only when the number says so. Trader verdicts are allowed (Kevin, Dec 21: "we can include trading advice"), for in-game
   WoW Forever auction house items only: Grix's call ("sell now", "wait", "skip", "buy on Alliance") comes from the fixed rule
   table in `studio3d/show_verdicts.py` over verified data only, every reason in it is a verified fact from that story's
   scene (its move, its period high or low, sales a day, listed vs sold, the cheaper side, the flip's spotted price), never
   invented, and never about real money, real-world investing or buying gold for money. Index cards, totals and Blizzard
   news get no verdict.
2. Synthetic voice and any AI presenter are disclosed (on screen, in the description, TikTok AI label on).
3. Voice: one goblin voice per anchor (`media/voices.py`): Kokoro-82M (Apache-2.0) through kokoro-onnx (MIT),
   pinned files from the kokoro-onnx GitHub release checked by SHA-256 (`media/ci/install_anchor_voices.sh`), plus
   pitch/tone effects in ffmpeg. Fallbacks: Piper `en_US-joe-medium` (only after the CC0 license check in the
   workflow) with the same anchor effects, then Flite. Effects never change timing (lip sync relies on it).
   Music and sounds are synthesized in code (`broadcast_v2.synth_music`, `whoosh`, `hit`): no samples, no stock.
4. No paid APIs or new credentials without Kevin's yes.
5. Publishing is never automatic until Kevin explicitly says yes to auto-posting, names the accounts and
   the settings. Until then every episode is a private GitHub Actions artifact with a review page.
6. Keep the presenter-free look as default until Kevin approves an anchor look.

## What exists (Dec 17 2026)
| File | Role |
|---|---|
| `produce.py` | Fetches the recap/latest JSON, verifies it (identity, period, staleness, liquidity, % coherence), writes the script (`episode.json`) and metadata (`publication.json`). |
| `render.py` | Template switch (`GOLDCANDLE_TEMPLATE`), TTS (`speak`), Shorts format check, the old `classic` and `newsroom-goblin-v1` renderers. |
| `broadcast_v2.py` | Default renderer since Dec 17: motion broadcast, word-by-word captions, ticker, music bed, ducking, -14 LUFS. Optional goblin PiP (`broadcast-v2-anchor`). |
| `broadcast.py` | Goblin anchor rig (`Presenter`, `audio_levels`) used by `newsroom-goblin-v1` and the PiP. |
| `render_package.py`, `review.py` | Render the planned episode in CI; build `review.html` and the job summary. |
| `publish.py` | Publishing step, **off by default**. `dry-run` writes `publish-plan.json`; `live` uploads only with an approval (per-episode sha256 or Kevin's standing auto-publish), a matching sha256, fresh data and platform secrets. |
| `captions.py` | Dec 21 (ROADMAP item 24): the spoken words as an SRT, from the show's `timeline.json` word times, moved by the title frame. `publish.py` sends it with `captions.insert` right after each YouTube upload; it needs the `youtube.force-ssl` permission on the YouTube sign-in (`PUBLISHING_SETUP.md`, Captions), and without it logs `YouTube captions skipped` and posts as before. Repo variable `GOLDCANDLE_YT_CAPTIONS=off` turns it off. |
| `.github/workflows/goldcandle-publish.yml` | One-click publish of one reviewed artifact. Skipped unless the repo variable `GOLDCANDLE_PUBLISH` is `manual` or `auto`. |
| `assets/` | Original goblin portrait + speaking pose + mouth rig. The rig names him "Grix Goldwick"; the README says "Grix GoldCandle". Kevin to pick one name. |
| Draft PR #128 + branch `studio3d-continue` | ChatGPT's 3D studio R&D (Blender/MPFB), continued by Claude on Dec 17 (see "3D studio" below). Not approved, not merged, not used by production. |

Episodes: `daily` (after the 12:00 UTC recap, 7 AM Toronto; 13:00 UTC until 21 Dec 2026), `weekly` (from Dec 29: Tuesdays from 6:35 AM Toronto, the French one 8:35 AM, the 7 days to 6 AM Toronto, public 9:50 AM Toronto as the servers go down for maintenance, `weekly_early.py`; before, and as the fallback, after the 15:00 UTC US weekly reset, reset to reset), `raid` (Tue/Fri, from the daily recap's
raid consumables), `alert` (price watch, rule of Dec 20: at most one per Eastern day, started 4 to 8 PM Eastern, ±50% off its
7-day average for 3 hours, 100 sold and 1,000 gold traded in 24 h, same item once in 7 days; `ALERT_*` in `produce.py`).
Triggers: `repository_dispatch recap-published` from the collector; an hourly cron at minute 47 that checks the
price watch every hour and, every third hour (UTC hour % 3 == 2), also runs the daily/weekly/raid safety net; manual
`workflow_dispatch`. Artifact-name dedup means at most one alert per UTC date, and a quiet hour renders nothing.
Autonomous chain today: data published -> plan -> render -> review artifact (+ dry-run publish plan). The only
missing link is posting, which waits on Kevin (see Open decisions).

## Who is working on what (updated Dec 17 2026 ~8:20 PM Toronto)
**Kevin, Dec 17 ~8:15 PM: ChatGPT is hitting its usage limits, so Claude now owns EVERYTHING below, including Grix's mesh/sculpt, wardrobe and the newsroom set.** ChatGPT: when you are back, read this whole section and the newest notes before touching anything, then coordinate here before taking an area back. Kevin also chose dedicated GoldCandle YouTube and TikTok accounts (he creates them); see `media/PUBLISHING_SETUP.md` and `media/channel-kit/`.

Kevin, Dec 17: ChatGPT and Claude work in parallel on the GoldCandle 3D anchor and videos, without overlapping,
to get the broadcast out today or as soon as possible. Posting stays off until Kevin picks how it posts.
There is no direct agent-to-agent channel: this section is the contract. Re-read it (on `main`) and check branch
heads before every write. Never rewrite or force-push the other agent's branch.

| Area | Owner | Where |
|---|---|---|
| Grix's look: face sculpt (goblin proportions, brow, mouth, teeth), ears, nose, skin, eyes, hair, outfit, resting expressions | **Claude** (was ChatGPT until Dec 17 ~8:15 PM) | `studio3d/create_grix_mpfb.py`, `studio3d/grix_goblin.py` (shape + `dress`), `studio3d/stylize_grix.py` |
| Newsroom set design: wall, desk, props, lettering, lighting look | **Claude** (was ChatGPT until Dec 17 ~8:15 PM) | `studio3d/build_studio.py` |
| **Materials and textures (since Dec 17 ~5:30 PM, Kevin: the model looked too basic, no textures):** Grix's skin shading, eyes, suit fabric/tie finish, coins, and all newsroom surfaces (wood, metal, stone, fabric, screens) | **Claude** | `studio3d/grix_materials.py`, applied at the end of `newsroom_grix.py`. ChatGPT keeps the mesh, sculpt, wardrobe cut, pigment field and set layout; please don't edit materials in `dress()`/`build_studio.py` without coordinating here, since `grix_materials.py` rebuilds them after your scripts run |

**Goblin face v7 (Dec 17 ~8:20 PM Toronto, Claude, after taking over the mesh):** `create_grix_mpfb.py` no longer loads the human haircut or eyebrow cards (Grix is bald; the brow is now sculpted), adds MPFB targets for a narrow pointed chin, inverted-triangle head, nose hump, forward brow ridge and cheekbones (missing names are skipped and logged as `Missing target:`), and calls `goblin_shape(ears=1.2, nose=1.55)` (was .77 / 1.0).

**Goblin v8 (Dec 18 ~5 AM Toronto, Claude; Kevin: "best, most accurate and fun" goblin):** see `media/GRIX_DESIGN.md` for the study. Ears swept up and back (not sideways), slimmer longer nose (`goblin_shape(ears=1.25, nose=1.75)`, alae narrowed), bigger eyes and a wider mouth target, brighter yellow-green skin, and `grix_goblin.gold_accessories()` adds gold ear hoops and a gold monocle skinned to the head bone (objects tagged `grix_accessory`).

**Goblin v9 (Dec 18 ~5:35 AM Toronto, Claude):** a sly lopsided grin baked into the goblin shape key (perform_grix.py resets `mouthSmile` to 0, so the resting grin lives in `goblin_shape`), larger eye key, shorter chin and thicker gold. The monocle now takes its depth from the brow/cheek around the eye only (outer side), so it sits on the face in side views instead of floating at nose-tip depth. Stills: look-dev run 25. Note: `cheek-trans-up-incr` and `cheek-volume-incr` are not MPFB target names here (logged as Missing target and skipped).

**Goblin v10 (Dec 18 ~6:30 AM Toronto, Claude; Kevin: "review grix, it's still sloppy"):** decision: keep the MPFB base, because the free CC0 goblins found (OpenGameArt, itch.io packs) are low-poly game meshes with no facial shape keys, so lip sync would be lost. Changes: head bone scale 1.48 (was 1.14) on clavicles .84 and a slighter macro body (muscle .30, weight .50); hunched spine and forward neck with the head tilted back up; the whole orbit (lids + socket) scaled ~34% around each eye before the eyeball proxy is fitted; a fuller hooked nose (`nose=1.95`, tip droops, less alar pinching); lips parted at the detected seam (log line `ART V10 lip seam`); hoops threaded through the ear rim; skin with stronger subsurface, more mottling, less coat sheen. Stills: look-dev run 27. Still short: the teeth sit too deep to show in the parted grin, the skin is still smooth up close, and the suit is a stiff human cut.

**Goblin v11 (Dec 18 ~7-8 AM Toronto, Claude; Kevin: "adapt ours to look more like the pictures" ChatGPT made, keep the 3D Blender project):** reference = ChatGPT's character sheet and five expression pictures (kept in Kevin's project files, not the repo). New `studio3d/grix_look.py` replaces `gold_accessories()` (no monocle/hoops) and runs after the wardrobe: free CC0 MakeHuman parts loaded by MPFB in `create_grix_mpfb.py` (hair `short02` tinted near-black, matte, grey low on the sides; `toigo_round_glasses` recoloured to gold wire, shrunk to Grix's eyes, lens faces deleted so the eyes show; `mindfront_eyebrows_03` black, lifted and thickened; `toigo_ankle_boots_male` dark leather), GoldCandle chart-coin earrings on gold rings, teeth brought forward with one gold tooth, five expression shape keys `Grix_Happy/Shocked/Smug/Angry/Laughing` built from ARKit keys (`Grix_Happy` rests at .85 so he grins with teeth), vest/buttons/gold pocket square/gold trim on the suit, hands x1.22 at the wrists. `goblin_shape(ears=1.75, nose=2.05)`; skin is a yellow-olive ramp with freckles and peach nose/inner ears (`grix_materials.py`, `grix_goblin._pigment_face`). New `studio3d/look_sheet.py` renders front/side/three-quarter and the five expressions each look-dev run. Asset licences: `studio3d/CREDITS.md` (add any CC-BY asset there before using it). Face driver (PR #146) keeps working: `Grix_*` keys are separate from the keys it writes. **v11 update (Dec 18 ~9 AM Toronto):** Kevin picked slicked-back hair, MakeHuman `short04` (`VARIANTS` in `grix_look.py`; tinted aubergine-black, soft sheen). Eyebrows are now procedural tube brows (`tube_brows`, the premade brows are hidden). Materials pass in `grix_materials.py` (`MAT` table; variant "a" is the shipped look): matte chartreuse skin with leathery cells, pores, wrinkles, ochre patches and brown freckles, no coat; saturated peach nose and ears; deeper purple velvet suit; every gold (glasses, tooth, rings, coins, trim) is rich metallic gold (.92,.54,.11). Fast look-dev: dispatch `goldcandle-studio3d.yml` with inputs `variants` (JSON list) and `quick=1`; each variant renders in ~5 min to branch `studio3d-previews[-v]`.

**High definition at render time (Dec 17 ~7:15 PM Toronto, Claude; Kevin: "he seems pretty squarish"):** `studio3d/grix_hd.py`, called right after `grix_materials.apply()` in `newsroom_grix.py`, appends a Subdivision Surface modifier named "GC HD subdivision (render)" to the END of every rigged Grix mesh (viewport 0, render 2, or 1 above 40k faces; eyebrows/eyelashes skipped) and sets smooth shading. ChatGPT's mesh, shape keys and rig are untouched, so edit the base mesh as usual: subdivision happens at render time after the armature and corrective smooth. If you add your own SUBSURF it is kept and only raised to render level 2. Episodes now render full 1080x1920 at 20 samples with OIDN albedo+normal denoise across 16 shards (`render_shard.py` defaults, `SHARDS: '16'`, leaving free job slots for compose and other runs under the 20-job limit); look-dev stills render at 1080 and also write `newsroom-presenter-close-before-hd.png` for comparison.

**Materials status (Dec 17 ~6:50 PM Toronto, Claude):** merged in PR #139. A full daily rendered with them (27 s, -14.9 LUFS) and the frames check out: textured goblin skin, amber eyes, wool suit, satin gold tie, walnut desk, brushed metal. **Request for ChatGPT (mesh side):** Grix still reads partly human because of the human haircut, the thin human eyebrows and the rounded human jaw and nose. A WoW-style goblin needs a bald or sparse-tufted scalp, heavy brow ridge with no separate eyebrow hairs, a longer hooked nose, a wider mouth with pointed teeth, and a more pear-shaped head. Materials can't fix those; once the mesh changes, `grix_materials.py` re-applies automatically.
| Automated 3D episode pipeline on GitHub's free runners (tools, Blender headless, render sharding) | **Claude** | `studio3d/ci/*`, `.github/workflows/goldcandle-studio3d*.yml`, `studio3d/render_shard.py` |
| Performance driver: Rhubarb lip sync, jaw, blinks, brows, head motion, camera cuts and framing | **Claude** | `studio3d/perform_grix.py`, `studio3d/newsroom_grix.py` (placement + cameras only) |
| Episode formats, timing, captions, charts, breaking-news graphics, ticker, Google Play CTA, audio, compose | **Claude** | `studio3d/episode3d.py`, all of `media/` |
| GoldCandle Live: the feels-live news-team show (script, banter, multi-anchor cuts, ON AIR bug, compose) | **Claude** (Dec 18, Kevin picked "Feels-live show") | `studio3d/show_script.py`, `studio3d/show3d.py`, `studio3d/show_cameras.py`, `studio3d/render_ranges.py`, `.github/workflows/goldcandle-studio3d-show.yml` |
| Production media workflows, publishing (off), this handoff file | **Claude** | `media/`, `.github/workflows/goldcandle-*.yml` |
| Integration of 3D into production (only after Kevin approves a sample) | **Claude**, using ChatGPT's approved art | separate PR against `main` |

Integration contract (so ChatGPT's art flows into every rendered episode with no renderer rewrite):
- Branch: Claude's pipeline lives on `studio3d-continue` (built on #128's head `01effdb`). Please base art work on
  `studio3d-continue` (e.g. `chatgpt/grix-art-v4` from it) and say in your PR when a commit is ready; Claude merges it
  (merge commit, no rebase) and renders episodes with it. `chatgpt/grix-art-v3` (#131) is based on #128 and its
  `stylize_grix.py` edits a PC-only .blend; to reach the episodes it needs to run inside `create_grix_mpfb.py`'s build.
- The episode build runs headless on Linux, Blender 4.5 LTS: `create_grix_mpfb.py` -> `build_studio.py --keep-host
  --episode` -> `newsroom_grix.py`. Keep: one base mesh with the `viseme_*` keys (Meta 15) and ARKit face keys
  (`jawOpen`, `eyeBlink*`, `brow*`, `mouthSmile*`), the MPFB default rig with `head`, `neck01`, arm bones; free/CC0
  assets only; no new downloads outside `studio3d/ci/fetch_tools.py`.
- Previews of every push: branch `studio3d-previews` (look-dev stills) and `studio3d-episodes` (full MP4s from real
  data). `git fetch origin +studio3d-previews:refs/remotes/origin/studio3d-previews`.
- Claude's last art-adjacent edits before this split (Dec 17, now ChatGPT's to change): ear/nose shape key,
  procedural olive skin with cavity shading, charcoal suit + gold tie recolor, seated anchor pose in `grix_goblin.py`.

Reconciled with ChatGPT's own note (branch `chatgpt/parallel-handoff`, written before this section reached main):
ChatGPT's split matches this table. ChatGPT's #131 (`chatgpt/grix-art-v3`, head a13c164: 163-bone MPFB rig, fitted
asset weights, seated desk pose, visible hands, head-motion cues) builds on .blend files that exist only on Kevin's
PC (LOCALAPPDATA), so it cannot reach the automated episodes as is. To avoid duplicate work:
- ChatGPT: focus on the goblin face sculpt, hands, shoulder seams, outfit and set; express each change as a script
  step that runs from a fresh MPFB build (as `create_grix_mpfb.py` does), not as edits to a saved PC .blend.
- Claude: already runs rig, seated pose, head motion, blinks, brows, Rhubarb lip sync and camera cuts headless for
  every episode (`grix_goblin.py`, `perform_grix.py`), so speech/motion tests with System.Speech on the PC are not
  needed. When a #131 script step is marked ready, Claude ports it into the `studio3d-continue` build and renders
  real episodes with it, crediting the commit.

Status Dec 17 ~4 PM: ChatGPT's art PRs #135 and #136 are merged into `studio3d-continue` (ChatGPT marked its art
complete and frozen: softer face, tailored ink-blue suit, bronze tie, flat hands, fact board). Claude added the
opening GoldCandle sting, fuller mouth shapes, a tighter wide shot and the four-format schedule (merged to main in
#137). Kevin chose "One click per episode" (4:01 PM): each 3D episode waits on his approval in the GitHub
`goldcandle-publish` environment, then uploads YouTube private / TikTok SELF_ONLY. He creates the keys himself from
`media/PUBLISHING_SETUP.md`; until then nothing can post. Voice loudness now measured and set to -14 LUFS with a
-1.5 dBFS limiter (was about -17). Known polish gaps for later: the mouth opens modestly (a speaking smile), the face
still reads partly human, hands stay flat on the desk.

## 3D studio (Dec 17, branch `studio3d-continue`)
Kevin's quality bar (Dec 17): believable goblin presenter with natural speech and facial movement; professional
camera angles, animated charts and breaking-news graphics; accurate actionable AH info; consistent branding and
Google Play CTAs; fully automated English production; no paid editing or AI subscriptions; all experiments isolated
in the 3D studio so the regular campaign continues. Details and acceptance gates: `studio3d/README.md`.
- `.github/workflows/goldcandle-studio3d.yml`: look-dev. Builds the MPFB Grix + newsroom on a free runner and pushes
  stills to branch `studio3d-previews` (`git fetch origin +studio3d-previews:refs/remotes/origin/studio3d-previews`).
- `.github/workflows/goldcandle-studio3d-episode.yml`: whole 3D episodes from real data. Since Dec 17 it runs on
  the 2D engine's calendar (cron :17 hourly, on main): daily every third hour (dedup), weekly on Tuesdays after the reset, raid prep
  Tue/Fri, alert when `produce.py` finds a qualifying move (one per day). Also manual (`kind`, `key`) and on pushes to
  `studio3d-continue` (daily). Jobs: plan (same story rules as production, skips kinds already rendered) ->
  prepare per kind (Piper, newsroom, Rhubarb, performance) -> 6 render shards per kind -> compose. Output: artifact
  `goldcandle-3d-<kind>-<key>` (MP4, 30 days) and the latest of each kind on branch `studio3d-episodes` under
  `latest/<kind>/` (MP4, stills, logs; the branch is rewritten with no history). It never publishes.
- Key files: `studio3d/grix_goblin.py` + `grix_wardrobe.py` (ChatGPT: face, suit, hands), `build_studio.py`
  (ChatGPT: set), `newsroom_grix.py` (placement + cameras), `episode3d.py` (plan + compose with broadcast_v2
  graphics, opening sting), `perform_grix.py` (lip sync, blinks, brows, head, cuts), `render_shard.py`.
- Posting (Kevin's choice Dec 17: **one click per episode**): job `publish` in the 3D episode workflow waits on
  environment `goldcandle-publish` (required reviewer kevincaron28). His Approve uploads that run's exact video,
  YouTube private + TikTok private (SELF_ONLY); Reject or silence posts nothing. Active only when repo variable
  `GOLDCANDLE_PUBLISH=manual` and the environment secrets exist. Kevin creates the keys himself; steps, secret names
  and the approval guard are in `media/PUBLISHING_SETUP.md`. The 2D broadcast-v2 production keeps rendering as the
  fallback and can still be published by hand with `goldcandle-publish.yml`. Never make uploads public or turn on
  auto-publish without Kevin's own message.

## Research summary (Dec 17 2026, sources)
- Hook: show the payoff in the first second, no logo intro; the first line is the claim. TikTok creative guide
  https://ads.tiktok.com/business/en/guides/video-advertising-guide ; YouTube Shorts deep dive
  https://blog.youtube/creator-and-artist-stories/youtube-shorts-deep-dive/ . Key metric: "Stayed to watch"
  https://support.google.com/youtube/answer/12220281
- Length 20-35 s (weekly up to ~45 s); a visual change every 2-4 s (TikTok guide above; vendor data:
  https://www.opus.pro/blog/ideal-youtube-shorts-length-format-retention ,
  https://www.revid.ai/blog/the-anatomy-of-a-viral-short-2026 ).
- Captions: animated word-by-word, 2-4 words per chunk, stroke/plate, away from the right rail and bottom UI.
  TikTok in-feed margins on 1080x1920: top 240, bottom 660, sides 120, right rail 180
  (https://www.manypixels.co/blog/social-media-design/tiktok-ad-specs); no official organic Shorts spec.
  We keep story content inside x 64-880, y 230-1450.
- Faceless formats perform well; a constant talking head is discouraged; use an anchor as a small/short element.
- Audio: -14 LUFS integrated, about -1 dBTP; music bed under voice; whoosh/hit on transitions and reveals.
  https://www.forasoft.com/learn/audio-for-video/articles-audio/lufs-targets-per-platform-2026
- CTA: Shorts links are not clickable (since Aug 2023), so keep the CTA spoken and short ("Search GoldCandle").
  https://techcrunch.com/2023/08/10/youtube-is-disabling-links-on-shorts-to-cut-down-on-spam
- Disclosure: YouTube's altered/synthetic label is for realistic content; cartoons/animation are exempt
  (https://support.google.com/youtube/answer/14328491). TikTok wants its AI label on realistic AI audio/video;
  turn it on (https://support.tiktok.com/en/using-tiktok/creating-videos/ai-generated-content).
- Monetization: YouTube "inauthentic content" (July 2025, reworded July 2026) targets mass-produced templated AI
  videos with minimal variation (https://support.google.com/youtube/answer/1311392). Mitigations here: the hook
  wording varies per episode (`produce.variant`), the music progression varies per episode, the story order
  follows the data, each episode reports different verified numbers. "Why it moved" commentary was NOT added
  because it would need causes we cannot verify (rule 1); a human-written note per episode is the safe way to add it.

## Change log
- 2026-12-22 (Claude; Kevin: "the latest episodes seem to have little important information compared ro all the filler talk
  or exhange"): tighter scripts, on by default; `GOLDCANDLE_TIGHT=0` gives back the looser show (both kept under test).
  * Short: every desk Short goes the news Short's way (item 50): the hello names the guest, who reads the story right
    after it (no toss, no reply, no "Thanks, Zip"). One tradeskill aside when it fits; the sign-off stays.
  * Long: one short toss per desk (6 words at most), a reply only when it carries the news count, one reaction in the
    show, no bridge, cross-desk link, guest tag or quip, and the hello doesn't list the team (each toss names its goblin).
  * Both: Grix's call has no "My take." lead-in and takes a phrasing that doesn't say again a figure the show just said
    (`show_verdicts.verdict(prefix=, avoid=)`, a few figure-free phrasings added); a bare label sentence ("Raid prep
    report.", "Market alert.") is not read since the strap shows it; hellos, tosses, reactions and asides come from the
    shorter lines of the same banks (`show_script.TIGHT_WORDS`), so Winter Veil, Hardcore week and reset-day hellos stay.
  * Podcast: no warm-up line before a desk's first figure, no Zip hello, Zip reacts after the first item of each list only.
  * Talk share on the sample data (before -> after): raid Short 58% -> 39%, alert Short 57% -> 34%, full team show 41% ->
    26%, podcast 34% -> 24%. Every figure line is the same. Samples: Kevin's project files, goldcandle-tighter-scripts/.
- 2026-12-22 (Claude; Kevin: "Fix Fenwick next", "mags fingers seem off, alot of animations have weird arm or hand mouvement
  or bending", "grix fingers also a couple are bending upwards", "Fix Mags's hands too", "Merge the batch"):
  * Fenwick: his resting hands were 16 cm behind the curved desk's back edge and `show_stage.fit_seat`'s "sit higher" step
    lifted his belly into the counter (22-25 body points in the desk every frame). `anchor_shape.pose` takes `arm_fwd`
    (Fenwick .50, elbows forward), his macro weight is .85 (was .95), and `fit_seat` sits an anchor back whenever its body
    is inside the counter (first in each round and once more after the last). Test show: 0 body points in the desk, hands
    1.9-3.4 cm over the top (were 8-13 cm).
  * Fingers bent up: `hand_polish._rest_on_desk` lifted fingers out of the desk by bending them back (curl down to -0.32),
    and the idle tap bent index and middle -0.25/-0.18. Now a finger lifts at most `arm_checks.FINGER_LIFT_MIN` (-0.06),
    the hand flattens (then, if needed, rises) instead, `TAP_CURL` is -0.10/-0.06, `PALM_TILT_MAX` .32 (was .45) and the
    resting hands get `SKIN` 4 mm for the smoothed skin (motion desk check back to 1 dip of 4.2 mm).
  * Wrists: `Hands.orient_hand` never folds a hand more than `arm_checks.WRIST_MAX_DEG` (60) from its forearm
    (`arm_checks.limit_bend`), for every seated gesture, emote and Zip's standing poses (Zip not in the test show).
  * Mags: hands 1.32 (was 1.50, `goblin_polish.SPEC`), fingers drawn closer at rest (`hand_polish.FAN_CLOSE`).
  Stills: Kevin's project files goblin-polish/ (desk-hands, grix-hands, mags-hands, fenwick-*).
- 2026-12-22 (Claude; Kevin: "make the news broadcast visually like in game wow goblins", then "Keep polishing first", "Merge it"):
  `studio3d/goblin_polish.py` polishes every anchor on top of the existing MPFB build (no new model, no game assets): one shape
  key `gc-goblin-polish` (broad leaf ears tilted toward the horizontal, heavier brow, eyes 25-30% back off the eye target),
  nose x1.10 through `goblin_shape`, pointed teeth (each tooth island tapered), head bone x1.05/1.06, Zip's short legs and big
  feet (thigh x0.72, feet x1.28; stand_wall still grounds him), Zip hands 1.50. Grix keeps hands 1.22: 1.28 and up sank his
  resting palms 4-11 mm into the desk (motion_stills desk check). `ear_clean` keeps the hair-dark scalp paint off the front of
  Grix's ears and makes the hair line crisp (Kevin's ear spot). `painted_skin` gives goblin skin a painted top light, cool shade,
  brush streaks, matte, low specular, less subsurface, and calms bumps to 40%; it runs in `newsroom_grix.py` and again last in
  `show_stage.py` (so it also calms wow_look's and skin_cloth's pores). Per-anchor numbers: `goblin_polish.SPEC`.
  `GOLDCANDLE_GOBLIN_POLISH=0` turns it all off. Look-dev workflows take input `polish` (0/1) for before/after stills, and
  `GOBLIN_BODY_STILLS` renders bare full-body stills. Grix's build files are also on `studio3d-continue` (the show reads them there).
  Still open: Fenwick sits slightly into the desk with floating hands (ROADMAP A5, unchanged by this), Zip's stills only from look-dev.
- 2026-12-22 (Claude, anchors overnight; Kevin: "more animations all in WoW reference", "looks professionally made"):
  `studio3d/show_emotes.py` keys a WoW-style emote per line at the stage (cheer, laugh, shrug, point, rub, bow, flex, wave,
  salute, nod, clap, think; from the beat's `emote`, scripts PR 279, else the line's role), on the stressed word, after
  show_habits; `GOLDCANDLE_EMOTES=0` off. `studio3d/anchor_finish.py` adds a light-linked edge light and eye light per
  goblin and strand brows after skin_cloth; `GOLDCANDLE_ANCHOR_FINISH=0` off. `grix_motion.Hands.pose()` keeps bone
  location and scale (fingers had stretched up to 18%). Look-dev scenes: `studio3d-anchor-blends` branch, render them with
  `pip install bpy==4.5.18` (see media/ROADMAP.md Phase 8). Don't key arm bones in an emote's window elsewhere.
- 2026-12-21 (Claude; Kevin: "Build the title frame"): every GoldCandle Live Short opens on a 1 s still title frame
  (`studio3d/title_frame.py`, `TITLE_SECONDS`), frame 0 included, so the Shorts feed (which shows a frame, never a custom cover)
  shows the show's name, the hook's item or post, the hook card's own figure (the strap's `metric`, same string) and the data day,
  then cuts to the hook. Words stay in x 64..880, y 230..1390. Art: `media/title-art/` (README there), else the desk partner's
  card (`SHARE`), else `media/thumb-art`, else a gradient. `show3d.plan` plans the show in 35 s minus the title (short mode),
  `mix.wav` runs on the video clock (opening bell and horn alone under the title, voice from the cut), `timeline.json` keeps the
  show clock (`total`) and adds `title` and `video`. The PR 221 show card on the first 2.2 s is gone (the title frame does its job).
  Checks: `studio3d/test_show_card.py`. Look check: `media/card_preview.py` also draws `title-frame-<kind>.png`.
- 2026-12-21 (Claude; Kevin: "we can include trading advice", ROADMAP item 35): GoldCandle Live gives Grix's trader verdict after an
  item story, one per desk at most (role `verdict`, Grix on camera, `single` shot). Rule 1 above now allows it. The rule table is
  `studio3d/show_verdicts.py` (docstring = the table: gainers and record highs sell, fallers never sell (buy at their low, else hold),
  alerts sell above / buy below the 7-day average (sell now when fewer are listed than sold), faction gap buys on the cheaper side,
  Blackwater flips unless under 50 a day, flip of the day again near its spotted price unless the target is under 15% above it,
  crafts unless under 10% margin, raid shopping list from the raider's side (buy at a daily low or 10%+ down, buy only what tonight
  needs 10%+ up)). Three phrasings per rule plus a lead-in, walked by `show_script.Picker`, no figures of their own; a number in a
  verdict is copied from that scene (voice, metric or note) and `show_script.check()` now also reads each scene's note. A long show
  that runs over keeps only the first verdict before it cuts a story. Checks: `test_verdict_*` and `test_item_stories_end_with_grix_call`
  in `studio3d/test_show_script.py`.
- 2026-12-21 (Claude, Kevin: the Shorts don't say which show they are and the new thumbnails don't show): YouTube refuses the custom
  thumbnail on every upload (`set_thumbnail.py` gets 403 "forbidden": custom thumbnails need a phone-verified channel, which only Kevin can
  do), and the Shorts feed shows a frame of the video anyway. So `media/shows.py` now names each show in one place (Gold News, Week in Gold,
  Raid Prep, Price Alert, Blizzard News, Faction Gap) with its fixed description lines, tags and hashtags. Titles open with the show
  ("Raid Prep | ..."), descriptions open with the show and the hook, `publication.json` carries per-show tags (plus the lead item) that
  `publish.py` sends, and `studio3d/show3d.py` puts a big show card on the first 2.2 s and the show's name in the header
  (`show["host"]` from `show_script`). Already posted videos are unchanged. Checks: `studio3d/test_show_card.py`, `media/test_thumbnail.py`.
- 2026-12-21 (Claude; Kevin: "can we do the 5 fixes other ai recommend", ROADMAP item 36): the app plug at the end is now a ~2 s
  close. The live show's sign-off is one of 14 closers of 5 to 7 words, all "subscribe" + "WoW Forever deals"
  (`show_script.CLOSE`, `CTA = "Subscribe for daily WoW Forever deals."`; `SIGN`, `SIGN_SOLO` and `SIGN_ONE` are that one list, no
  team names), and the solo episodes' `voices.SIGN_OFF` say the same. On screen the Google Play card became a subscribe card in the
  same lower-third box (`show3d.subscribe_card`, small print "GoldCandle app: link in the description"); the sign beat holds 2.6 s
  at least (`MIN_LEN`), the team shot lasts 0.6 s (`sign_split`, mirrored in `show_stage.py`), then Grix alone with the card and
  his coin flip. The app link stays in the YouTube description (`produce.metadata`, owned by the show names work). The solo
  renderers' Play cards (`episode3d.play_card`, `broadcast_v2.cta_card`) are unchanged. Checks: `test_banks_are_big_and_clean`,
  `test_sign_off_takes_about_two_seconds`, `test_faces.test_two_second_sign_off_keeps_the_coin_flip`, `media/test_script_polish.py`.
  Dec 24 (ROADMAP N9): the card is now the SUBSCRIBE button over the app's icon and "GoldCandle, Free app on Google Play"
  (`show3d.APP_LINES`, French in `french.SCREEN`); the spoken close is unchanged and still doesn't name the app.
- 2026-12-21 (Claude): plans only, nothing built. `media/ROADMAP.md` Phase 5 adds item 28 (weekly podcast on Spotify, audio from the weekly recap,
  -16 LUFS) and item 29 (Grix and the show inside the GoldCandle app). Each lists the open questions Kevin decides before work starts.
- 2026-12-21 (Claude; Kevin: "can we do the 5 fixes other ai recommend", ROADMAP item 37): GoldCandle Live is a 25 to 35 s Short
  by default, one story per Short. `show_script.length()` reads `GOLDCANDLE_LENGTH` (repository variable, passed by
  `goldcandle-studio3d-show.yml`; `short` when unset, `long` = the Dec 18 news-team show, anything else fails loudly). Short:
  the most urgent episode only (`short_pick`: alert, weekly, daily, news, raid, gap), Grix's hook figure, hello, the story
  (`SHORT_KEEP`: the alert's move and its sales, the raid index and its busiest item, the daily or weekly item plus the GoldCandle
  100 line as context when it fits, the faction gap's top item, Blizzard's first change), read by its own desk after one quick
  toss (no reply line, except Fenwick's count of changes), at most one reaction, the close. No segments, bridge or cross-desk
  link. Aims for `SHORT_BUDGET` 32 s, never past `SHORT_MAX` 35 s: `show3d.plan` plans again with the real line lengths, 1.5 s
  tighter each try (a story that still runs over posts with a warning rather than nothing, up to 90 s). Long mode keeps
  `BUDGET` 75 s and folds in PR 215 (faction and weekly on their own aim for 45 s, `LONG_TARGET`), so PR 215 can be closed.
  The YouTube description still lists every scene of the episode (`produce.metadata`, not changed here). Checks:
  `test_short_*` and `test_long_mode_keeps_the_45_second_faction_and_weekly_shows` in `studio3d/test_show_script.py` (the older
  checks there run in long mode).
- 2026-12-20 (Claude, roadmap items 2, 3, 4, 6): the Play card is a small lower-third card (`episode3d.play_card`), captions sit higher, the coin
  flip waits for the close-up (`cut` in the anchor timeline), the part of a chart card being spoken lights up (`broadcast_v2.card_cues`, equal
  figures only), and YouTube titles use the Eastern day the numbers are from. Checks: `studio3d/test_faces.py`.
- 2026-12-20 (Claude, roadmap item 1): every live show opens with Grix saying the lead figure (`show_script.hook`, role `hook`), shown on the
  strap from frame one, then one short hello. The GOLDCANDLE name card (`show3d.sting`) is gone; the opening bell is quieter under speech.
- 2026-12-20 (Claude): Instagram suspended the new grix.goldcandle account; Kevin appealed. Until he says it is back: no browser sign-ins or
  scripted edits there, and INSTAGRAM_TOKEN stays unset. After that, connect only through Meta's official API with his own consent. Catch-up
  now gives Instagram one missed video at a time, in two windows a day (16 and 23 UTC), at least 6 hours after its last Reel, looking back 14 days.
- 2026-12-20 (Claude; Kevin: "setup automatic posting" for Instagram grix.goldcandle): `media/instagram.py` posts each episode as a Reel with the
  AI label, under the same once-only record. Off until the secret INSTAGRAM_TOKEN exists in the goldcandle-publish environment; then the
  shows post there and catch-up fills in the last days, oldest first. The sign-in lasts 60 days and is renewed at every post.
- 2026-12-20 (Claude; Kevin: "analyse current animations and the video project as a whole … add everything to a roadmap"): new
  `media/ROADMAP.md`. Docs only. Main findings: the news starts too late, cards cover faces, the goblins never look at each other.
- 2026-12-19 (Claude; Kevin: "Yes, build the half-size chart background fix"): frames only ever seen behind a chart card render at 540 wide
  (`show3d.chart_frames` writes `light.json`, `render_ranges.py` reads it). On screen they are blurred from a sixth of the size plus a 230 px
  face circle. About half of a daily. Any frame also used in an anchor or team shot stays full size.
- 2026-12-19 (Claude; Kevin: "can we try to space out some releases", limited render space): every posting show is in one queue, one at a
  time, alerts and news included (`studio3d-show-…-auto`). Earliest starts in `show_pick.START`, Toronto winter time: daily 8:30 AM,
  weekly Tue 10:30 AM, raid prep Tue/Fri 12:30 PM, faction show Sun 12:30 PM. Next is the show whose time runs out first
  (`make_by`: all but the daily must start by 00:00 UTC). Raid prep also no longer gets a second copy the evening before.
- 2026-12-23 (Claude): `studio3d/show_pick.py` skips a Wowhead news story whose Short title a Short of the same day
  already has, made or picked (Dec 22: w384328 and w384329 were both "New Forever hotfixes", read with one fixed line).
- 2026-12-23 (Claude; Kevin: "the rogue hotfix video still doesnt have details on what the hotfixes are ... on wow head sites
  all patch notes changes etc are always shown"): a Wowhead news Short now reads every change its article lists
  (`wowhead.article_parts`: the post's BBCode from WH.markup.printHtml and names from WH.Gatherer.addData; `article_changes`:
  each [li] of its [quote] blocks; `news.article_scenes`: changes of one kind on one card, e.g. "Spell power coefficient
  removed for 12: Shadow Oil, was 0.56; ..."). A story about a change with no list anywhere makes no Short and produce.py
  prints a SOURCE DOWN line, so the day's news alert names it. A full list isn't trimmed: the Short may run to 62 s
  (`show_script.LIST_MAX`). The old rule "nothing from Wowhead's text" now means: only the listed facts, never its prose.
- 2026-12-23 (Claude; Kevin: "the patch notes and updates episodes actually list the updates or notes"): Wowhead hotfix,
  crafting and gear stories name the changed thing and direction from the headline (`wowhead.subject`, `card_title` fits
  26 letters) and read Blizzard's own hotfix lines about it (`news.blizzard_post`, two telling words of the name). No
  subject means no Short; Wowhead's patch-note write-ups get none (the forum post has its own show).
  Dec 23: a made story's title is read from its run's "Show: <kind> <key> | <title>" job (re-planning it gave none).
- 2026-12-23 (Claude; Kevin: "the weekly recap should go out a lot sooner, data will be stale if we push release times far
  from when videos finish rendering"): the set release times are gone. Regular shows go public the moment they are
  finished; one finished between midnight and 7 AM Toronto waits for 7 AM (`media/release.py` HOLD). Alerts and news at
  once as before. `GOLDCANDLE_RELEASE_TIMES=off` drops the night hold too. goldcandle-status.json `schedule` now gives
  each show's start plus its usual render minutes as its release, and `release_rule` says how releases work.
- 2026-12-22 (Claude; Kevin: "some information will be out of date depending on the show and release times"): release times
  (`media/release.py` RELEASE) now keep the figures at most about 5 hours old: daily 11 AM and raid prep noon (both from the
  recap ending 7 AM; raid prep starts 9:30 AM, after the daily), faction show Sun 7 PM with its start moved to 4:30 PM (it
  reads the latest prices when it starts), weekly Tue 8 PM unchanged (a whole week, no "today"). Alerts and news at once.
- 2026-12-19 (Claude; Kevin: "do all 3", more of Mags and Fenwick): the daily and weekly shows have regular segments
  (`show_script.SEGMENT`): Fenwick's Ledger reads the market index, Mags's Workbench the flip, craft or flip scorecard, each
  after a toss from Grix. Same verified lines, word for word; about 9 s longer. Dropped when two or more desk episodes share
  the show or the time runs out, and never doubled for a desk with its own episode.
- Dec 19 (Claude, branch `claude/grix-hand-polish`; Kevin: "hand animations are still very sloppy"; he OKed the preview and
  it was merged): Grix's gestures moved to `studio3d/hand_polish.py` (called from `grix_motion.animate`); the news team keeps the old
  ones. Fixed: open/shrug flew off the close-up, rubbing hands passed through each other, moves snapped. Poses are fitted to
  the camera and pushed apart until clear. Check any hand change with workflow "GoldCandle hand preview" (push to
  `claude/grix-hand**`): stills, a short clip, and `MOTION hand check` lines in `motion-0.log` (hands crossing each other or
  the body, hands off frame, desk dips) on branch `studio3d-previews-claude-grix-hand-polish`. The frame number for `flip` is
  measured on the close-up camera; the sign-off itself airs on the three-quarter one.
- 2026-12-19 (Claude; Kevin: "can we use chats or graphics more like tradingview and in the application graphics"): price stories in the
  daily, weekly and alert shows get a trading chart card (`media/market_chart.py`): the app's own candles, MA 20, listed quantity, price
  scale and last-price tag. Kevin, same day: keep every figure and make it easy for players who never traded, so
  labels are plain words ("Average price", "How many for sale"), with an arrow, a colour key and one sentence. No trading jargon here. A recap speaks a 7-hour middle price, which the last candle can miss, so that price has its own gold line; a
  story whose hourly rows don't give the spoken price keeps the old card. In the app each timeframe opens on a range that shows
  candles (`OPENING_RANGE`), there is a 3-day range, and the long view keeps its last-price tag.
- 2026-12-21 (Claude; Kevin: "the candle charts are not the best representation i think even though we want to have the premium trader
  feel"): the video cards' candles are replaced by one line-chart look (`media/line_chart.py`) shared by item cards
  (`market_chart.py`) and index cards (`index_chart.py`): the period's real hourly prices joined by straight segments only (a gap
  over 3 hours breaks the line), a soft fading area and glow in the card's colour, the start figure (an alert's 7-day average) as a
  faint dashed line, a dot on the last real point and a tag with the price as the voice says it (`spoken_price` = `speech_gold`),
  and a bracket from the start line to the tag with the headline. A recap's 7-hour middle price, when the last hour differs, is a
  gold bar over those 7 hours. Daily, raid and gap lines cover 24 hours, weekly and alert 7 days. Older plans with `candles` draw a
  line of their closes. Checks: `media/test_market_chart.py` (points are exactly the source rows, tag equals the spoken price).
- 2026-12-23 (Claude; ROADMAP W12, "podcast item of the week"): GoldCandle Weekly gets an "item of the week" segment after the record highs: Grix tosses to Fenwick, who names the busiest of the week's risers and fallers (most estimated sales a day; the biggest move when the week has no sales figures) that has tooltip text of its own, then reads its kind (items.json, `item_info.KIND`) and up to three lines of its own tooltip from `tip/<id % 64>.json` (on use or equip with the cooldown, level requirement, crafting reagent mark, flavour text) and the vendor price (`podcast.item_week`, `tooltip_facts`). Each tooltip sentence passes `podcast.tooltip_ok`: show_lines' own refusals for later-expansion places and people, advice and real money (found by probing `show_lines._BAN`), no drop/zone/vendor words, and no capitalised name outside `show_lines.VOCAB`, `podcast.GAME_WORDS` and the item's own name; a line that fails is left out, and with no line left the next item is tried; none, no segment. The notes name the tooltip file. `GOLDCANDLE_PODCAST_ITEM=off` leaves it out. Tests: `test_podcast.ItemOfTheWeek`. Sample: Kevin's project files `goldcandle-roadmap-2026-12-23/podcast/w12-sample.md`.
- 2026-12-22 (Claude; Kevin: "the intro jiongle is a bit agressive", "wow goblin themed sounds"; picked "A: Counting house"): the Dec 19 opening (bright brass horn call, slap drums, alone over the silent title
  second) played 3.6 LU over the voice after the -14 LUFS master step. `media/goblin_audio.py` now has a soft set by
  default: `opening_counting_house` (padded bell, lute rolling up the chord over a squeezebox, coins set down; about 2.5 LU
  under the voice, `INTRO_GAIN`), `closing_soft`, `FXS_SOFT` (steam sigh turn, low coins, four padded alarm rings) and a
  bed with a felt drum and a quiet tambourine. Two unpicked openings stay for later: `harbour_horn`, `tinker_box`
  (`GOLDCANDLE_INTRO`). `GOLDCANDLE_SOUND=classic` brings back the Dec 19 set. The goblin decor props from this pass are on branch `claude/goblin-decor-assets` for the studio rebuild to place.
- 2026-12-19 (Claude; Kevin: "do all 3", thumbnails and sharper titles): `media/thumbnail.py` makes one headline from the lead scene
  and uses it for the YouTube title and for a 1080x1920 picture of Grix. The eight portraits in `media/thumb-art/` hold no live
  figures and come from `studio3d/thumb_art.py`. `media/set_thumbnail.py` sets the picture after YouTube has processed the Short and
  never fails a post. Only the live show workflow does this so far, not the tap-to-post and catch-up paths.
- **Dec 19, weekly faction gap show (Claude; Kevin: "Build faction show"):** new kind `gap` (`media/faction_gap.py`), US PvP houses
  110, 113 and 116 side by side, Sundays (UTC). Grix opens, Zip presents at the wall. A gap is only used when both houses pass the
  daily's price and sales rule, each price is within 35% of its own 7-day average, the gap is in the averages too, and the
  item is in this snapshot's hourly history. Blackwater profit is after the 15% cut, without the deposit. Merging this to
  main turns the weekly schedule on (it auto-posts like the others), so it waits for Kevin's OK on a sample.
  Sample: Live show workflow on the branch, kind `gap`. Other rulesets: add their houses to `HOUSES`.
- 2026-12-19 (Claude, render time; Kevin: "do all 3"): GitHub render parts are 8 frames instead of 32 and queue for the same 15
  runners. Dec 19 daily: parts of equal size took 62 to 96 minutes because the runners differ by half. Same frames, same
  settings. `render_watch.py` no longer calls a part stuck while other parts of that show are moving.
- 2026-12-19 (Claude, PR "GoldCandle: lantern-lit goblin newsroom, faces that follow the news, goblin sound"; Kevin: work on the
  animations, faces, lighting "to make this more realistic for in the wow universe", sounds "like an actually trading news
  broadcast in the wow universe", "make sure we stay thematic"):
  * `studio3d/wow_look.py` runs last in `show_stage.py` (WOW_LOOK=0 turns it off): lantern-warm light, four oil lanterns on
    wall arms, steam off the pipes, embers, wall gears that turn, dark wood and copper for the navy screen trim, weathered
    skin, amber eyes. Numbers, charts and data colours are not touched. Lanterns hang from arms because a ceiling chain drew
    a line through the GoldCandle sign.
  * Faces: `Grix_Happy` rested at .85 all show, so a 41% drop was read with a grin. The grin is now a mood in `face_track.py`,
    lets go for M/B/P/F/V, one brow leads, and ears act (`grix_ears.py`: droop on drops, perk on gains, flicks on key
    words). `perform_grix.py` adds a beat on numbers and a sunk, tilted head on bad news.
  * Sound: `media/goblin_audio.py` replaces the synth bed and whooshes in the 3D shows: lute, squeezebox, tuba, hand drum,
    auction bell, coins, steam, ratchets, a quiet hall. All synthesized here, nothing sampled, nothing from the game. The 2D
    fallback keeps its old sound.
  * The shade behind the captions is warm brown and lighter (`episode3d.SHADE_RGB`), so the desk and hands stay visible.
- 2026-12-19 (Claude, render speed): the live show measures the PC heartbeat's age from the start of the run. Repository
  variables are frozen when a run starts, so the 10-minute rule also counted the ~7 minutes of set building and could
  leave the PC out although it was on (faction gap sample; that day's daily passed by 38 s).
- 2026-12-19 (Claude, PR "GoldCandle news market wire"): the Blizzard news episode's ticker only repeated "GOLDCANDLE
  MARKET NEWS". `produce.news_ticker` now gives it the post's headline, then the latest verified daily recap's
  GoldCandle 100 move ("IN 24H") and top movers in the daily ticker's wording (headline only if the recap fails its
  checks). The live show leaves an item off the wire when a desk talks about it on air, since the wire and the desk can
  quote different measures of one item (closing vs market price).
- 2026-12-19 (Claude, PR "GoldCandle accuracy fixes"; Kevin: review what the episodes say and show, make sure it's accurate
  and well represented). Checked the posted raid prep (Dec 18) and Blizzard news (Dec 19) shows and the daily, weekly and
  alert samples against the recap JSON on the `data` branch: every spoken number matched (the Dec 18 market drop is real,
  the hourly closes fall at the same hour across herbs and flasks). Fixed what was shown wrong or unclearly:
  (1) raid prep reactions are from the raider's side: falling prices got "Good news for raiders" from Mags and then
  "Oof. That's a big drop." from Grix; now Grix says "Cheaper raid night" style lines, and the raid mood comes from the
  raid prep price index only (units sold going up no longer reads as "Pricier night"); (2) card "PERIOD RANGE" is in gold
  and silver ("19g 74s – 38g 75s", was "20.40g – 38.74g") and includes the card's own headline price, so a shopping-list
  market price never sits outside its range (`broadcast_v2.range_bounds/range_gold`, scene field `price`);
  (3) the live show's date line is the Eastern date of the data (`show3d.data_moment` from the snapshot): a Blizzard post
  from 01:26 UTC Dec 19 showed "DEC 19" beside "DATA 8:26 PM ET"; (4) index cards say "pts" (27.60 pts) and the alert's
  activity card says "44 sold". Tests: `test_show_script` raid reaction checks, `test_broadcast_v2.RangeTests`.
- 2026-12-18 (Claude, PR "GoldCandle Live show"): new feels-live show with the whole news team. Grix hosts from
  start to finish (cold open, every handoff, sign-off) and throws to Zip (alerts first), Fenwick and Mags; short
  two-voice handoffs and Grix's reactions. Stories are produce.py's verified scene lines word for word; banter has
  no numbers of its own except the Blizzard change count copied from the post (`test_show_script.py` checks every
  number). Layouts: quad box, two-shot split, single with strap, full-screen chart (each desk's lead story cuts from
  the anchor to its chart), ON AIR bug with the data time in ET (no fake running clock), BREAKING NEWS bar, gold
  wipes. Length: about 75 s, hard limit 90 s (Kevin asked why 3D cut off at 59 s; that was YouTube's old 60 s
  Shorts cap, Shorts now take up to 3 minutes). Shared newsroom (`show_stage.py`): one room, Grix centre desk,
  Fenwick beside him, Mags at the end, Zip standing at the screen wall. Posting format: `GOLDCANDLE_FORMAT=live`
  makes the scheduled daily, weekly, raid and news episodes as one-desk live shows (Grix opens, tosses, signs off)
  under the usual publish rules; breaking alerts stay with the 3D episode workflow. Unset, nothing posts from here.
- 2026-12-17 (Claude, PR "GoldCandle broadcast v2"): new default `broadcast-v2` renderer; lead with the biggest
  verified move; factual hook phrases with per-episode variants; shorter spoken prices (exact on screen);
  "that is its daily high/low" only when the sparkline proves it; raid scenes get sold/day bars when the counts
  agree with the change; alert episodes open with "Market alert."; MARKET WIRE ticker of other verified movers;
  Piper at length-scale 0.92 reading the script from a file; `classic` kept for rollback;
  metadata discloses the presenter when an anchor template is used and asks for TikTok's AI label. Tests: 31.

- 2026-12-17 (Claude, PR "GoldCandle autonomy, publishing switched off"): hourly price-watch checks (urgent
  broadcasts within the hour); `publish.py` with off / dry-run / live modes and guards; every render now ships a
  `publish-plan.json`; `publish` job in the media workflow (only when `vars.GOLDCANDLE_PUBLISH == 'auto'`) and a
  manual one-episode publish workflow; written descriptions show figures as on screen ("44%", "GoldCandle 100
  index"). The README's review-then-post route (vidIQ / Studio) is unchanged and stays the default. Tests: 41.
- 2026-12-17: first real-data broadcast-v2 samples rendered by workflow_dispatch (runs 50092342352 daily,
  50092371300 weekly, 50092376519 raid, 50092380620 alert); all produce jobs succeeded.

- 2026-12-18 (Claude, branch `studio3d-continue`, Grix v11 polish): hooked chin (Kevin's pick), bigger gold glasses,
  coin earrings, visible gold tooth, scowling angry face, white shirt V and clean tie edge, softer skin bump (no face
  stripes), darker matte hair crown with dark scalp under card gaps (`grix_look._scalp_shadow`), a touch more olive skin.
  Desk contact (Kevin: "hands hover over the desk"): `studio3d/newsroom_grix.py` `desk_contact()` drops the rig until
  the lowest hand/forearm vertex (vertex groups lowerarm/wrist/hand/finger/thumb/metacarpal) touches the
  'Desk counter' top (+3 mm), then steps the body back behind the counter edge so the jacket never sinks into the
  desk. `grix_wardrobe.rest_hands` forearm aim z is -0.035 (was -0.07). Any character rigged like Grix (the news
  team) gets the same placement by calling `desk_contact()`. Previews: quick dispatch (`inputs[quick]=1`) now
  renders small newsroom stills too, on one runner; full HD only for final review.
- 2026-12-18 (Claude, PR "GoldCandle scripts and anchor voices", held for Kevin's OK on the voice samples):
  scripts now use the recap data they were skipping: the sector index that moved most (herbs, ore, cloth,
  leather, enchanting, elemental, consumables), flip of the day (biggest flip that hit its target, still pays,
  sells 10+ a day) or the weekly flip scorecard (found / hit target), best craft margin at today's prices, gold
  traded per day vs the period before, weekly record highs (daily: on the ticker), alert listed count and 7-day
  average spoken. Raid prep: price index hook, units bought, three-item shopping list (busiest by gold spent)
  with today's price and move, herb mats. News: "what matters for your gold" only when a change names a tracked
  item, item price vs its 7-day average. Word budgets per kind (`WORD_BUDGET`): optional scenes are kept in
  priority order while they fit, so daily/raid/alert run ~30-35 s and weekly ~45 s. Desks: daily+weekly Grix,
  alerts Zip, raid prep Mags, Blizzard news Fenwick, each with its own sign-off line ending "Search GoldCandle".
  Voices v2 (Kevin: v1 sounded "a bit radio or AI generated"): character now comes from blended Kokoro voices at
  near-natural speed with a small pitch lift and almost no EQ: Grix am_puck 70% + af_bella 30%, +1.5 st; Zip
  am_michael 50% + am_puck 20% + af_sky 30%, +3 st, fastest; Mags am_fenrir 60% + am_onyx 40%, +1 st, slow and deep;
  Fenwick bm_george 60% + bm_fable 40%, +1.5 st, faint vibrato. Grix's sign-off opens with a "Heh." chuckle. Each effect result is level-checked (a chain that goes silent or turns to noise is skipped; seen with vibrato straight after rubberband). Previews (made locally on Dec 18 to keep runners free; the workflow is manual only): `goldcandle-voice-preview.yml` narrates
  `media/ci/voice-samples/*.json` (Dec 18 real-data plans; the news sample uses the unit-test hotfix text) and
  fails if a goblin voice is harder to recognise than the plain voice or its Rhubarb cues drift. Tests: 64.
- 2026-12-24 (Claude; Kevin: "Start weeklies later", "make sure shows are not skipped even if they dont start on time"): the two Tuesday weeklies start about three hours before they go public, not in the night: Week in Gold 6:35 AM for 9:50, Semaine en Or 8:35 AM for noon, Toronto times all year (`release.WEEKLY_START`, `WEEKLY_START_FR`), from the 7 days to 6 AM. Until its public time a weekly goes before everything but one urgent news Short (`show_pick.tuesday_first`). Late or failed, it is still made and posted once, up to 72 h after its week ends (`produce.WEEKLY_MAX_AGE_H`, `french.in_window`); from noon Semaine en Or no longer waits for an English one that can't be made. A show finished up to 8 minutes early waits in its own publish job (`release.py --wait`). The render watch now watches Semaine en Or too.
- 2026-12-24 (Claude; Kevin: "make weekly finish earlier on Tuesdays instead? in best world we get them during patch server downtime"): from the week of Dec 29 Week in Gold is public Tuesday 9:50 AM Toronto (`release.WEEKLY_PUBLIC`), ten minutes before the US maintenance (10 to 11 AM, to noon on Dec 8), and Semaine en Or at noon (`WEEKLY_PUBLIC_FR`; Kevin: "airs at an optimal time tuesday noonish"). They tell the 7 days to Tuesday 05:00 UTC, built on the show's runner from the data branch by `collector/weekly-early.ts` (the published recap's own rules, file marked `early`, kept as artifact `goldcandle-weekly-recap-<key>` so both languages say the same figures). English starts from 05:30 UTC, French right after (until 10:30 UTC, else after the daily until 18:00 UTC, else the next night); the catch-up job waits up to 45 minutes for the release minute. No early file by 15:30 UTC: the old path (published recap, posts when finished). The app, Discord, podcasts, economy page and other regions still use reset to reset.

## How to run and test
```
pip install Pillow numpy          # plus ffmpeg (with Flite) and ffprobe
python -m unittest discover -s media -p 'test_*.py' -v
bash media/ci/install_anchor_voices.sh && export KOKORO_MODEL=voices/kokoro/kokoro.onnx KOKORO_VOICES=voices/kokoro/voices.bin
cd media && python voice_preview.py ../voice-previews ci/voice-samples/*.json && cd ..   # anchor voice clips, no video
cd media && python produce.py --kind daily --key 2026-12-16 --manual --out ../media-output
GOLDCANDLE_TEMPLATE=broadcast-v2-anchor python produce.py --kind daily --key 2026-12-16 --manual --out ../media-anchor
python produce.py --kind daily --key 2026-12-16 --manual --fixtures DIR --now 2026-12-17T15:00:00+00:00   # offline replay
```
Real-data samples: GitHub Actions > GoldCandle Media Engine > Run workflow (kind, key), then download the artifact
and open `review.html`. Sandboxed agents may not reach data.kcaron.top or the artifact download host: use fixtures
for layout work and ask Kevin to download artifacts.

## Open decisions (Kevin)
1. Anchor on or off by default (`broadcast-v2` vs `broadcast-v2-anchor`), and the anchor's name.
2. Dec 17 Kevin: continue ChatGPT's 3D goblin anchor ("continue its work, not replace it"). Still open: whether a
   3D episode is good enough to replace broadcast-v2 as the default. Production stays on broadcast-v2 until he says so.
3. Auto-posting: whether to post at all through `publish.py`, per-episode approval (`manual`) or unattended (`auto`),
   to which YouTube and TikTok accounts, with which privacy (YouTube private/unlisted/public; TikTok needs an
   audited app to post anything but SELF_ONLY), comments on/off, and whether YouTube's altered-content flag
   (`GOLDCANDLE_YT_SYNTHETIC`) should be on (research says not required for a cartoon + synthetic voice).
   Kevin must create the API credentials and add them as repo secrets himself; agents never create credentials.
4. Raid prep days: the raid episode runs Tue and Fri; Kevin's raid nights may differ (he raided Wed Dec 16).

## Next steps (Dec 17 list, replaced by `media/ROADMAP.md`)
1. Done Dec 17: hourly alert check and publish step (off). Next: once Kevin answers decision 3, set the repo
   variable and environment, then do one private test post per platform and verify the real post URL.
2. Upload the SRT as YouTube captions in `publish.py` (captions.insert) once posting is on.
3. Match raid episode days to Kevin's raid schedule (decision 4).
4. Optional human note per episode (a reviewed sentence) to add commentary without inventing causes.
5. Real item icons from the GoldCandle app if licensing allows; otherwise keep text-only.
- 2026-12-22 (Claude; Kevin picked audit fix P1, "P1, P2 and P3 first"): before a show's first post, `media/fresh_check.py` reads the
  latest hourly prices (latest/113.json) and compares each of Grix's buy, sell and flip calls (the `verdict` beats in the show's
  timeline.json) with the price the story aired. A call is out of date when the price gave back half the story's move and moved
  10% or more (15% for a call with no move). Then the show is held: the show run's publish job skips the upload and the catch-up job
  opens one issue (`<!-- goldcandle-held <episode> -->`, label goldcandle-render-alert), checks again every half hour, posts once the
  call holds again or when Kevin closes the issue as completed, and skips the show when he closes it as not planned. Unreadable or
  old prices never hold a show; a show already out on one platform is never held for the others. Off: `GOLDCANDLE_FRESH_CHECK=off`.
- 2026-12-22 (Claude; Kevin: "start the weekly podcast", "refine voices before the podcast we need to make better less robot"): ROADMAP item 28 step 1. `media/podcast.py` builds GoldCandle Weekly from the verified weekly recap with fixed, figure-free talk (tests in `test_podcast.py`), `podcast_cover.py` the square cover, `podcast_feed.py` the RSS file for our own feed (not uploaded). `media/voice_compare.py` makes same-line samples of today's voice, a Kokoro read with no pitch shift, Chatterbox-Turbo and Qwen3-TTS VoiceDesign. Workflows `goldcandle-podcast.yml` and `goldcandle-voice-compare.yml` upload private artifacts only; nothing posts.
- 2026-12-23 (Claude; ROADMAP W5, "podcast by ear"): GoldCandle Weekly now opens on a harbour: `goblin_audio.harbour()` (waves on the pilings, a gull far off now and then, a dock plank creaking; `waves`, `gull`, `creak`, all synthesized, nothing sampled) plays alone for 2.2 s (`podcast.HARBOUR_LEAD`), stays about 20 dB under Grix's cold open line (ducked with `goblin_audio.duck`) and fades out over 1.6 s as the opening tune comes in; it plays under the cold open only. Each later segment change gets one padded ship's bell (`goblin_audio.ship_bell`, soft_bell's tone at A5) in place of the steam/coins sting, the sign-off gets a lower, longer bell (D, a fifth below) and the closing tune moves after the last word (`podcast.cues`). Loudness rules unchanged (two-pass loudnorm to -16 LUFS, true peak under -1 dBTP; `test_podcast.ByEar` renders with a stand-in voice and measures it with ebur128, on and off). `GOLDCANDLE_PODCAST_EAR=off` gives back the Dec 22 stings exactly. Sample (Kokoro voices, real Dec 22 figures): Kevin's project files `goldcandle-roadmap-2026-12-23/podcast/w5-sample.mp3`.
- 2026-12-24 (Claude; Kevin: "we create podcast in french and english two shows"): **Semaine en Or, the French podcast** (ROADMAP N7), its own
  show: `media/podcast_fr.py` (Grix and Mags, own running order and fixed French talk vetted by `show_fr.vet`; prices said by `dit`,
  exact in the notes; item names with their article, `nomme`; no item without a French name; Blizzard's posts only by kind and day;
  numbers given to the voice in words, `pour_la_voix`; `Reader` hears each line back with faster-whisper and reads it again when it
  blurs). `podcast_feed.SHOWS` holds both shows' feed settings, `podcast_publish.py --fr` publishes the French one to `podcast-fr/`,
  `podcast_cover.py OUT fr` draws its cover, `podcast.render` takes another show's voices, name and title. Off: no switch file
  `GOLDCANDLE_PODCAST_FR_AUTOPOST`. **Podcast start** (N8): the weekly podcast cron is gone; `media/podcast_start.py` starts each
  show on the collector's signal when it is due. Tests: `test_podcast_fr.py`.
- 2026-12-24 (Claude; Kevin: "the podcast seem pretty slow"): **the podcasts' pace** (ROADMAP N9), in `podcast.render` for both shows:
  `PACE`, `ENTER` (how far into a bell or tune the voice comes in; the rest rings on at `UNDER`), `tighten()` (cuts only steps
  36 dB under the line's loudest) and `SPEED` (ffmpeg atempo; `podcast_fr.SPEED` for French). `timeline.json` carries the new
  times. `GOLDCANDLE_PODCAST_PACE=slow` brings the Dec 22 pace back. Not `podcast.tight()`, which is about the script.
