# GoldCandle video roadmap

Written 2026-12-20 by Claude. Kevin asked for a review of the animations and the whole video project, with everything worth
improving in one list that can be worked through slowly, some of it with ChatGPT or Gemini. Read `media/AI_HANDOFF.md`
first: its hard rules apply to every item here (verified numbers only, original goblin art, free tools, plain words for WoW players).

**How to use this file:** take the top open item, put your name and the date in its Status, work on your own branch, and tick it
off in the same pull request. One item per pull request. Any change to how a public show looks or sounds needs a sample that
Kevin has approved before it merges, because merging to `main` reaches the next public show.

## Clean stop, January 1, 2027

Kevin asked for everything to be finished and then closed. This is the whole list of what is still open; an open box further down that isn't
named here is an idea nobody started. Nothing here is a permission: merges and public posts are Kevin's own decision. The shows make and
post themselves from GitHub, without an assistant.

| Open | State | Waits for | Next step |
|---|---|---|---|
| **First: the store page** | Nine texts sent to Google's review Jan 1, 11:33 AM | Google, usually within 7 days | Read the French page on Google Play: it must name Europe, Korea and Taiwan, and nine languages. If refused: Play Console, Publishing overview |
| **First: the recap link in Discord** (PR 497) | Merged Jan 1 on Kevin's yes | The recap of Jan 2, after 7 AM Toronto time | One look: the post links the recap page on kcaron.top. If not, read the Post recap run |
| The big money story (P30d, PR 491) and the raid bill in gold (P30g, PR 492) | Merged Jan 1 on Kevin's yes | Their first shows: raid prep Jan 1, 4 to 5 PM; daily 7 to 8 PM | One look. To go back: set `GOLDCANDLE_BIG_MONEY` or `GOLDCANDLE_RAID_BILL` to `off` in the show's workflow |
| The long weekly on YouTube (N4) | On since Jan 1 (Kevin: "merge all 4"); the file `GOLDCANDLE_LONG_WEEKLY` is on main | The first one: Tuesday Jan 5. The podcast starts at noon Toronto and starts the video about 1 PM; it takes about 5 minutes | One look at it that afternoon. To stop it: delete the file `GOLDCANDLE_LONG_WEEKLY` |
| The question ending (G3) | The test stops by itself after Jan 3 | Jan 3 | Read it in `results-log.csv` (branch `results`). To keep it, Kevin picks; otherwise nothing to do |
| The faction show at its new hour, and its price card (P28f) | Live | Sunday Jan 3 | One look at the video |
| More Blizzard news (item 23, PR 500) | Live since Jan 1, 4:14 PM on Kevin's yes ("Yes, all three"): up to six news Shorts a day, posted by themselves | Blizzard's next WoW Forever post (none since Dec 21) | Look at the first hotfix video. To go back: repository variable `GOLDCANDLE_MORE_NEWS` = `off` |
| Raid prep stopped by its own number check (Jan 1) | Fixed, live since 4:33 PM on Kevin's yes (PR 508); that day's raid prep was posted once, at 5:55 PM | Nothing | From PR 509 (merged on his yes) a title rounds 8.5% up to 9%, as Grix says it: see it in the next raid prep, Tuesday Jan 5 |
| Grix's coin without his hand (Jan 1 daily, 0:37) | Built as a draft (PR 511), stills checked on six goodbyes; Kevin, Jan 1: "Fix both" | Kevin's yes to merge | After the merge, look at the next goodbye with the coin. The stage log says "STAGE coin: ... with his hand" for every show that has it |
| Player-made news (G2) | On; no story has passed its rules yet | The first three, for Kevin's OK | Each waits in a "Ready to post" issue |
| A line for the podcasts in every video's description (N5, N7) | Merged Jan 1 (PR 497) | The next show | One look at its description |
| New Facebook reels into their playlists (N3b) | By hand only | Now and then | Meta Business Suite, Content, Playlists |
| Darkmoon Faire (W11), Sunday fishing (W9) | Built and waiting; not built | A Blizzard date; a look in the game | Put the date in `src/data/events.json` |

**The recap pages on kcaron.top** (plan of December 14, 2026). Live since December 14: the hub, Today's market, and a page per weekly and monthly recap for US PvP Horde, English and French, rebuilt by the Post recap workflow. Merged January 1, 2027: the pages say their real hours (reset to reset, live), the Discord recap links to them, and the app does from its next update. Left: the other auction houses, once Search Console shows the first pages are indexed; a picture per recap for shared links (the workflow has the images, they would go to R2); item pages, after that.

Built January 2, 2027 (Kevin: "do the show"), waiting for his yes: P30e, P30f, P30h, P30i, P30j and the gestures (49). French voices for Zip and Fenwick (N7): samples made, he picks. Kept for later: the "later, not built" list of P28. Grix in the app (29) is live since 1.10.0 (January 2).

## What was reviewed
- The first faction show (Dec 20, 67.5 s) and the Dec 19 daily sample (49.6 s, 720 wide, older chart card): a frame every 3 seconds and short motion strips.
- The Dec 20 price alert, earlier the same day.
- The code that plans, animates, frames and posts a show.
- Public view counts on the YouTube channel (Dec 20, about 11:30 UTC).
- Not reviewed: YouTube Studio or TikTok statistics (no access), and how the show sounds to a listener (only loudness was measured).

## What already works (keep it)
- Every figure comes from checked data, and tests compare the spoken numbers with their source.
- Four goblins who look different, an original lantern-lit newsroom, and a clear navy and gold style.
- Lips close on M, B and P; moods follow the news; ears react; Grix's hands no longer pass through each other.
- Candle charts in plain words, steady loudness (-14 LUFS), and a queue that renders one show at a time.

## What holds it back
| # | Finding | Evidence |
|---|---|---|
| 1 | The news starts late. The show opens with a name card and introductions. | Faction show: first story at 9.5 s. Our own research note says to show the payoff in the first second, with no logo intro. |
| 2 | The goblins are hidden for most of the show. | Faction show: chart cards fill 46.6 of 67.5 s (69%). Grix and Zip are then a 230 px circle. |
| 3 | Graphics cover faces. | The opening name card covers Grix's mouth while he speaks. At the sign-off the Google Play card covers his nose and mouth, and the caption sits on his forehead. |
| 4 | Nobody looks at anybody. | Code: eye movement is small glances around the camera, and head sway is the same talking or listening. "Thanks, Zip" is said to the camera. |
| 5 | Gestures follow the clock, not the words. | `grix_motion._plan` places them at fixed offsets in a scene. `point` and `rub` are planned for chart scenes, where the body is blurred or in the circle. |
| 6 | The coin flip leaves the picture. | Faction show, about 63 s: hand and coin are cut off at the left edge. The pose is fitted to the close-up camera but airs on the team shot. |
| 7 | Chart cards go still after about 2 seconds. | `draw_card_dynamic` finishes its reveal by 1.7 s; one faction card then stays about 13 s. |
| 8 | The bottom of the frame is empty. | Below the ticker (y 1390 to 1920, 28% of the height) there is only dark floor or desk. Apps cover part of it, so it must stay free of text, but it need not be dead. |
| 9 | Movement is 15 pictures a second, shown twice each. | `ANCHOR_FPS = 15`, video at 30. Graphics move at 30, so the goblins look choppier than the cards. |
| 10 | We don't learn from results. | Nothing in the repo reads views or watch time. Seven Shorts are up, with 5 to 220 views. The Blizzard news one leads with 220; the price shows have 5 to 88. That is far too few to prove anything, but worth watching. |
| 11 | Shows can look mass-produced. | YouTube won't pay for AI videos "made with generic or unoriginal templates giving the impression of mass production". A shared intro and outro is fine if most of the video differs ([policy](https://support.google.com/youtube/answer/1311392?hl=en)). Our openings, tosses and sign-offs come from two or three lines each. |

## The list
Checked against merged pull requests on Dec 23, 2026: items whose PRs merged are ticked with the PR number.
Size: **S** under half a day, **M** about a day, **L** several days, as rough guesses. Render cost is per show.

### Phase 1: quick wins, no extra rendering
- [x] **1. Open on the news.** Grix's first words are the biggest verified move ("Pristine Scale: 20 percent cheaper on Alliance"), with the figure on screen in the first second. Name and team come after it, in one short line. Who: Claude. Size: M. Done when: the first story figure is spoken and shown within 2 s in every show kind. Status: done, merged Dec 21 (PR 213) after Kevin's yes.
- [x] **2. Keep graphics off faces.** Shrink the opening name card to a small corner bug; move the Google Play card to the lower third beside Grix; place captions by where the head is (`head_uv` is already saved per camera). Who: Claude. Size: S. Done when: a test fails if a card or caption overlaps the speaker's eyes or mouth. Status: done, merged Dec 21 (PR 213) after Kevin's yes.
- [x] **3. Keep the coin in frame.** Fit the `flip` pose to the camera that airs, or start it after the cut to Grix alone. Who: Claude. Size: S. Done when: hand and coin stay inside the frame for the whole flip. Status: done, merged Dec 21 (PR 213) after Kevin's yes.
- [x] **4. Charts that keep moving.** After the reveal, light up each part as it is spoken: first price, second price, then the difference. Word times are already in `timeline.json`. Who: Claude. Size: M. Done when: no card is still for more than 3 s. Status: done, merged Dec 21 (PR 213) after Kevin's yes.
- [x] **5. Shorter faction and weekly shows.** Cut the weakest story rather than speed up. Who: Claude, Kevin picks the length. Size: S. Done when: Kevin has chosen between a 45 s and a 65 s version. Status: replaced by item 37 (PR 234, merged Dec 21); PR 215 closed.
- [x] **6. Matching dates.** The faction show's YouTube title said Dec 20 while the video said DEC 19 (data from 6 PM Eastern). Use the data date in both. Who: Claude. Size: S. Status: done, merged Dec 21 (PR 213) after Kevin's yes.
- [x] **7. Results log.** A daily job that saves views, average percentage watched and engaged views per Short, so later choices rest on numbers. `averageViewPercentage` and `engagedViews` exist in the [YouTube Analytics API](https://developers.google.com/youtube/analytics/metrics); "viewed or swiped away" is not listed there, so Kevin would read that in YouTube Studio. Needs one more YouTube permission from Kevin. Who: Claude, plus Kevin's click. Size: M. Status: done Dec 23. PR 304 merged Dec 22 on Kevin's word; his Allow (issue 363, Dec 23) added captions and the watch-time permission; the YouTube Analytics API was turned on in the GoldCandle Publisher Cloud project on his yes (Dec 23, 7:26 AM Toronto). The 12:27 UTC run logged 15 Shorts with watch time on, to `goldcandle-results.json` on R2 and `results-log.csv` on the `results` branch. Left as an idea: a results card on the owner dashboard.

### Phase 2: goblins that feel alive
- [x] **8. Look at each other.** In team shots the listener looks at the speaker most of the time, with glances away; the speaker looks at the person they name, then back to the camera. Eyes move first, the head follows. Who: Claude. Size: M. Render cost: none. Done when: "Thanks, Zip" is said to Zip. Status: done, merged Dec 21 (PR 229) after Kevin's yes.
- [x] **9. Listeners react.** Nods, a raised brow, a grin or a wince from Zip, Mags and Fenwick that follow what is being said, not just the scene's mood. Who: Claude. Size: M. Render cost: none. Status: done, merged Dec 22 (PR 261) after Kevin's yes.
- [x] **10. Gestures on the word that matters.** The hand lands on the stressed word (a figure or an item name), with a short wind-up before it. Plan gestures only where the body is visible. Who: Claude. Size: M. Render cost: none. Status: done, merged Dec 22 (PR 262) after Kevin's yes.
- [x] **11. Better hands for the team.** Give Mags and Fenwick the polished hands Grix already has (`hand_polish.py`); check Zip's separately (`stand_wall.py`). Who: Claude. Size: M. Status: in progress Dec 21. Every key keeps one quaternion sign (PR 224, merged). Done: merged Dec 22 (PR 254) after Kevin's yes.
- [x] **12. A signature habit each.** Grix flips his coin, Zip bounces on his toes, Mags thumps the desk, Fenwick adjusts his monocle. At most one per show. Who: Claude animates; ChatGPT draws the key poses (brief A). Size: L. Status: done, merged Dec 22 (PR 266) after Kevin's yes. Jan 1, 2027: on a goodbye of 2.0 to 2.1 s the coin and a salute were both keyed, and the coin flew alone. Now one rule decides, no move is keyed over the coin, the coin rides down in the hand, and `studio3d/coin_check.py` leaves the coin out of a show where it is not with the hand.
- [x] **13. Goblins beside the charts.** A layout with the goblin waist-up next to the card, pointing at the part being discussed, instead of the small circle. Who: Claude; ChatGPT can mock up layouts (brief B). Size: L. Render cost: higher, because those frames go back to full size. Try it on one story per show first. Status: done, merged Dec 22 (PR 244, switched on by default for the lead story in PR 309) after Kevin's yes.
- [x] **14. Camera life.** Slow push-ins on big figures and a slight drift in team shots. Who: Claude. Size: S as a 2D move, M in 3D. Status: done, merged Dec 22 (PR 243).

### Phase 3: look and sound
- [x] **15. Smoother movement.** Test making the in-between pictures with [RIFE](https://github.com/hzwer/Practical-RIFE) (free, MIT licence) instead of showing each twice. Risks: smeared fingers and lips; speed on GitHub's runners or the GTX 1060 is unknown. Who: Claude. Size: M. Done when: Kevin has compared 10 s both ways. Status: open Dec 23 check: built and merged Dec 22 behind a switch that is off (PR 245); waits for Kevin's 10 s comparison. Done another way Dec 23: smoother motion is on by default (PR 377, P11), so the in-between test isn't needed.
- [x] **16. Use the empty bottom.** Light the desk front and add quiet, text-free life there: coins, candle glow, a tool in use. Who: ChatGPT for ideas (brief B), Claude builds. Size: M. Status: done, merged Dec 22 (PR 256) after Kevin's yes.
- [x] **17. Skin, cloth and light.** Zip's face is washed out by the wall screens in wide shots; suits are stiff; skin is smooth up close. Who: Claude; ChatGPT paints reference close-ups (brief A). Size: L. Status: open. Zip's face part merged Dec 21 (PR 223); suits and skin up close in progress Dec 21. Done: merged Dec 22 (PR 257) after Kevin's yes.
- [x] **18. More varied talk.** At least 12 openings, tosses, reactions and sign-offs per goblin, so shows stop repeating. No numbers, prices, causes or advice in them. Who: Gemini or ChatGPT writes (brief C), Claude checks and adds tests. Size: S. Status: done, merged Dec 21 (PR 227) after Kevin's yes.
- [x] **19. More lively voices.** Excitement on big moves, a pause before the figure, small goblin sounds between lines. Timing must stay exact for the lips. Who: Claude. Size: M. Status: done, merged Dec 22 (PR 259) after Kevin's yes.
- [x] *Dropped (Kevin, January 1, 2027).* **20. Better lip movement.** Compare today's Rhubarb with NVIDIA's free [Audio2Face-3D](https://github.com/NVIDIA/Audio2Face-3D-SDK) on one sentence. Its code is MIT, its models have their own licence to read first. It asks for an NVIDIA card with CUDA 12.8 and 4 GB of memory; GitHub's free runners have no such card, so it could only run on Kevin's PC. Dec 22: its SDK needs TensorRT 10.13 or later, and TensorRT 11 runs only on cards of compute capability 7.5 and up (RTX 20 series onward); the GTX 1060 is 6.1, so it very likely cannot run there (the 10.13 support page was not checked). A10's co-articulation was done instead, with no PC. Who: Claude. Size: L. Status: research only
- [x] **21. Thumbnails on every path.** The tap-to-post and catch-up paths set no picture yet. YouTube also refuses pictures until Kevin verifies the channel's phone number. Who: Claude, plus Kevin's click. Size: S. Status: done another way, Dec 21: YouTube Shorts can't take an uploaded cover even on a verified channel (Kevin verified it Dec 21), so each Short now opens on a 1 s title card that works as its cover (PR 237, merged). Done: merged Dec 21 (PR 237) after Kevin's yes.

### Phase 4: growth and speed
- [ ] **22. One test at a time.** Change one thing (opening, length, title) for a week and compare in the results log. Needs item 7. Who: Claude reports, Kevin decides. Size: S each. Status: framework built Dec 22 with item 7: tests go in `media/experiments.json` (name, the one change and its switch, start, end, show kinds); tests may not overlap; the results log compares the Shorts during a test with the same number of days before it (at least 7) and says "too few to tell" under 5 Shorts a side. No test is set yet. Suggested first test once the log has a week of watch time: the opening line (item 1 style payoff vs a question hook) on the daily, one week each
- [ ] **23. Lean into what gets watched.** If Blizzard news keeps leading after about 10 more Shorts, give Fenwick's news more slots. Who: Kevin decides. Status: waiting for data. Dec 22: the results log names a kind as ahead only once it has 10 Shorts and twice the others' median views (`results_log.by_kind`); the 3 Dec 21 news Shorts are the first of the ten
  **Jan 1, 2027, Kevin: "More news".** Built in PR 500 (`media/more_news.py`), live since Jan 1, 4:14 PM.
  - *Why there was no news video after Dec 23:* Blizzard posted nothing about WoW Forever after its Dec 21 mage post, and Wowhead reported no change after Dec 22. Nothing was left out in those days.
  - *What the rules left out before that:* (1) the forum got one video a day, made from the day's first post, so later posts that day were lost; (2) a hotfix Wowhead reported was dropped on any day Blizzard posted something; (3) a fault: since Dec 23 a list with five or more changes could not become a video, because the show kept four (`show_script.PRIORITY`) and its own check then refused the show. No long list came after that day, so nobody saw it. Fixed in `show_script.segment_scenes`, whatever the switch says.
  - *The rules now:* every WoW Forever post by Blizzard staff gets its own short video when it lists a change no video said yet, or has one whole sentence that says something changes, is fixed, opens or gets a date. Wowhead adds what isn't on the forum: nerfs, buffs and hotfixes with a readable list, and a date Blizzard set when headline and report agree on it. At most six a day, oldest first. A change is said once. A list reads what touches gold first, as many changes as fit in about half a minute, and says how many the post has in all.
  - *Still no video:* guides, finds, opinions, "we're looking into it", a change with no list we can read, anything from a player. All fact checks stay, the daily stays separate, and player-made news (G2) is as it was.
  - *Try it on past days:* run the workflow "GoldCandle news rules on past weeks (read only)". It lists every post, what got a video and why the others didn't. It makes and posts nothing.
  - *To go back:* set the repository variable `GOLDCANDLE_MORE_NEWS` to `off` (GitHub, Settings, Secrets and variables, Actions, Variables). The next check uses the old rules.
  - [ ] Kevin's yes to merge. [ ] One look at the first long hotfix video. [ ] After ten more news videos, compare the views again in `results-log.csv` (branch `results`).
- [x] **24. Captions file on YouTube.** Upload the spoken text with each Short, for accessibility and search. The live show does not write a captions file yet. Who: Claude. Size: S. Status: done, merged Dec 22 (PR 251, captions for posted Shorts in PR 287) after Kevin's yes.
- [x] *Dropped (Kevin, January 1, 2027).* **25. Other realm types** for the faction show: Normal, RP and RP-PvP. Each is another full render. Who: Claude. Size: M. Status: open. Dec 21: the daily gained an ALL RULESETS card (one item on all four US rulesets, `media/rulesets.py`), which covers the other rulesets with no extra render. Dec 22 suggestion: keep it that way until the results log shows the faction show is watched; a full Normal, RP or RP-PvP faction show is about 35 more render minutes each on GitHub's free runners
- [x] *Dropped (Kevin, January 1, 2027).* **26. Faster renders.** First measure the half-size chart frames on GitHub (merged Dec 20). Then render the still room once and only the goblins per frame, if shadows and lantern light still match. Who: Claude. Size: L. Status: first measured show Dec 22: the Dec 21 daily (run 51043062794) took 34 min from plan to posted video on GitHub's free runners, 8 render parts of about 9 min each (11 at most). That is well inside the 7:30 AM start for a 6 PM release, so the still-room idea waits until a show kind runs past about 2 hours (Item 27, a computer bought for rendering, was taken off on January 1, 2027: Kevin, "Yes, all six". Shows render free on GitHub.)

### Phase 5: future updates (planned, not started)
Kevin asked for these on Dec 20 as plans for a future update. Nothing here is built, and nothing goes public until Kevin
has seen or heard a first private sample. The hard rules in `media/AI_HANDOFF.md` apply as for every other item.

- [x] **28. Weekly GoldCandle podcast on Spotify.** An 8 to 12 minute audio version of the weekly reset: Grix hosts, Zip reacts, made from the same weekly recap file as the Tuesday Short, with no video render. Free tools and free hosting only. Who: Claude builds; Kevin answers the questions below and owns the Spotify account. Size: L. Status: planned (Kevin, Dec 20: "plan the podcast and add to roadmap for a future update"). Dec 22: step 1 built (Kevin: "start the weekly podcast in parallel"): `media/podcast.py` (Grix hosts, Zip reacts, Fenwick reads the market index, Mags the flips, crafts and raid supplies), `podcast_cover.py` (3000 px), `podcast_feed.py` (RSS for hosting B, not uploaded), `voice_compare.py` (Kevin: "refine voices before the podcast ... less robot") and two private workflows; a full week reads in about 5 minutes until the news and faction gap segments are added. Next: Kevin picks the voice and answers the questions below; the suggested defaults are 8 to 12 min, Grix and Zip with Fenwick on news weeks, hosting B, Tuesday noon, Spotify first, "GoldCandle Weekly", kcaronprojects@gmail.com Dec 23: a private episode passed every Apple and Spotify check and the feed fixes merged (PR 391); Kevin: "i love the podcast", "Start posting": posting on (switch file `GOLDCANDLE_PODCAST_AUTOPOST`, PR 395), first public episode Tuesday Dec 29 at noon Toronto. Spotify step: N5. Done: live. First public episodes came out on time: English Dec 29, French Dec 30.
- [ ] **29. Grix and the show inside the GoldCandle app.** The latest episode, Grix's weekly take and Grix as the app's guide, inside the app (this repo: `src/`, Android through Capacitor, version 1.7.0). Who: Claude builds; Kevin picks the pieces and approves screenshots. Size: M for the first app update, L for everything. Status: planned (Kevin, Dec 20: "a way to integrate grix and this project in the goldcandle app"). Dec 22: piece 1 is done another way (the app's Today's show card and episode list read `shows.json`, Dec 21). Next step: pieces 2 and 3 together in one app update (Grix's weekly take on the recap screen, Grix on the welcome tour and empty screens), English Grix lines, linking out to YouTube so the privacy policy stays as it is; screenshots for Kevin before any release. Jan 1, 2027: pieces 2, 3 and 4 built as a draft: Grix's take on every recap with the best flip, Grix on the welcome screen and on the empty alerts and watchlist screens, in all nine languages, with his own stills (`public/grix/`). Waits for Kevin's look at the pictures, then for the app version after 1.9.0. Left: the podcast player (5) and alerts in his style (6)
- [x] **51. Profession leveling calculator in the GoldCandle app.** Pick a profession, your skill and your goal, and get the cheapest crafts to level it at today's prices on your own auction house, with one shopping list (plan below). Who: Claude builds; Kevin approves screenshots before a release. Size: M for the first version, L for everything. Status: merged Dec 26 on Kevin's word (PR 450: eight crafting professions, recipe source choice, backup crafts, shopping list and the copied line for the addon; PR 455: Mining with smelting, Herbalism, Skinning and Fishing, so all twelve professions, Kevin, Dec 26: "make sure all professions are in the level up calculator we didnt foget any primary or secondary"). Players have it since Dec 31, 2026: app 1.9.0 is on Google Play, as a direct download and on the website. PRs 460 (rank prices, ten enchants' new reagents) and 466 are merged for the version after 1.9.0, on its own yes (Kevin, Dec 25: "add to goldcandle application roadmap, a level up profession calculator like wowcraft.io"). Next step: the "Still to do" list in the plan; trainer prices need the game on Kevin's PC. Done: what is left is the next app version with PRs 460 and 466, on Kevin's yes.

#### Plan for item 28: the weekly podcast
**What it is.** An audio show each week, after the US reset recap is ready. Grix reads the week's verified figures and
Zip reacts between them. Fenwick can guest for the week's Blizzard news. It lives on Spotify (and, if Kevin wants, Apple
Podcasts and other apps), so it adds nothing to the YouTube feed.

**Length, honestly.** The weekly recap file (`recap/113/weekly-<key>.json`) keeps at most 5 risers, 5 fallers, 5 record
highs and 5 crafts (`LIMIT = 5` in `collector/weekly.ts`), plus the GoldCandle 100, the sectors, the flip scorecard, gold
traded and raid consumables. Read at about 150 words a minute with short reactions, that is roughly 6 to 8 minutes. Two
segments the pipeline already verifies each week bring it to about 8 to 12 minutes: the week's Blizzard posts (`news.py`)
and the Sunday faction gap (`faction_gap.py`). A full 15 minutes would need talk without figures, which is where shows
start to sound padded, so 8 to 12 is the suggested target.

**Running order.**
1. Cold open, about 15 s: the week's biggest verified move, payoff first, as in the Short.
2. Short music sting and "This is GoldCandle Weekly" (name to be decided).
3. The whole market: GoldCandle 100 and the sector that moved most.
4. Risers: up to 5, each with price, change and estimated sales a day. Zip reacts after each.
5. Fallers: up to 5, same shape.
6. Record highs, then the flip scorecard and the best crafts.
7. Gold traded and raid consumables.
8. From the newsroom: the week's Blizzard posts (Fenwick) and the latest faction gap, when they exist.
9. Sign-off with "Search GoldCandle, free on Google Play."

**Script.** A new `media/podcast.py` builds the script from the weekly recap with the same helpers the Shorts use
(`speech_gold`, `speech_pct`, `move_phrase`, the mover checks in `produce.recap_episode`), but without the Short's word
budget (`WORD_BUDGET["weekly"] = 92`). Each line is tagged with who says it. The banter between figures comes from fixed
line lists that hold no numbers, prices, causes or advice (the same lists as item 18 and brief C), so the talk varies from
week to week but no line can carry an unchecked figure. No AI model writes any figure. Tests compare every spoken number
with the recap file, as `test_script_polish.py` does for the Shorts.

**Voices.** `voices.say(text, wav, anchor)` per line: Kokoro first, then Piper, with each anchor's effects, exactly as
today. Lines are joined with short pauses (about 0.3 s inside a segment, about 0.8 s between segments). Audio has no lip
sync to keep in step, so pauses can be natural.

**Mix and loudness.** Reuse the original synthesized music and sounds in `goblin_audio.py` (`opening`, `closing`, `bed`,
`coins`), but play music only at the open, between segments and at the close. A music bed under 10 minutes of talk tires
the ear. Loudness for podcast is **-16 LUFS integrated, true peak no higher than -1 dBTP** (Apple's podcast spec, which
Spotify does not contradict); the Shorts stay at -14. Export MP3, 44.1 kHz, mono 128 kbps (Spotify takes MP3 from 96 to
320 kbps). A 12 minute episode is about 12 MB. Episode notes list each figure with its data time, the source link and the
AI-voices disclosure.

**Render time.** Audio only, so minutes rather than hours on GitHub's free runners (a guess, to be measured on the first
sample). It never competes with the video render queue.

**Getting it to Spotify.** Two free ways:
- **A. Spotify for Creators hosting.** Kevin makes the show on Spotify for Creators. Each week the workflow builds the MP3
  and notes as a private artifact, and the episode is uploaded on the Spotify for Creators site (it takes MP3, M4A or WAV
  and can schedule). I found no upload API for it, so this is a weekly upload by hand or by a browser session. Its RSS feed
  can be turned on to reach Apple and others, but turning it on shows the account's email address in the feed.
- **B. Our own feed, hands-off.** The workflow puts the MP3 and a podcast RSS file in the Cloudflare R2 storage that already
  serves `data.kcaron.top`, and the feed is submitted once to Spotify (and Apple, Pocket Casts and others if wanted). After
  that each new episode appears by itself. A year of episodes is about 0.6 GB, so check R2's free limit when building.
  Spotify confirms ownership once with a code sent to the email in the feed. A switch file like `GOLDCANDLE_YT_AUTOPOST`
  keeps new episodes private until Kevin turns posting on.
- Suggested: B, because the goal is a show that runs without Kevin, and it matches how YouTube posting already works.

**Cover art.** A square cover with original Grix art from the channel kit (`media/channel-kit/`). 3000 x 3000 px is the
common size; check Spotify's and Apple's current cover rules when building.

**Steps when it starts.**
1. `podcast.py`, the line lists and tests; one private sample episode as a GitHub artifact for Kevin to hear.
2. Kevin answers the questions below and, for A, makes the Spotify for Creators show.
3. The publishing step, behind the switch file.
4. First public episode after Kevin's yes.

**Open questions for Kevin.**
1. Length: 8 to 12 minutes (what the data fills), or 15 with more talk?
2. Voices: Grix and Zip only, or Fenwick on the news and Mags on raid weeks too?
3. Hosting: A (Spotify for Creators, a weekly upload) or B (our own feed, posts by itself)?
4. Day and time: Tuesday at noon Toronto like the weekly Short, or another slot?
5. Spotify only, or also Apple Podcasts and the other podcast apps?
6. Show name: "GoldCandle Weekly", or another?
7. Account: kcaronprojects@gmail.com, like the YouTube channel?

#### Plan for item 29: Grix and the show in the GoldCandle app
**Pieces, smallest first.**
1. **Latest episode card.** On the Overview tab and the weekly recap screen (`src/ui/WeeklyRecap.tsx`), a card with the
   newest Short: thumbnail, title, date and its verified headline. Tapping it opens YouTube (or TikTok) outside the app.
   The media workflow writes a small `episodes.json` (kind, date, title, headline, video links, thumbnail) next to the
   market data the app already reads, so new episodes show without an app update. Size: M.
2. **Grix's weekly take.** The weekly recap screen opens with Grix's picture and the same headline line as that week's
   verified episode, as text. Size: S once piece 1 exists.
3. **Grix as the app's guide.** His original art on the welcome tour (`Onboarding.tsx`), empty screens (no alerts or
   watchlist yet) and the alerts screen. Art from the existing stills, or from ChatGPT with brief A. Size: S to M.
4. **Flip of the week with Grix.** The flip scorecard the weekly recap already carries, shown as a Grix card. Size: S.
5. **Podcast player.** After item 28, play the weekly episode inside the app from the feed's MP3, no Spotify sign-in.
   Size: M.
6. **Alerts in Grix's style.** Later and opt-in: price alert notifications worded in Grix's voice, text only. Size: S.

**Rules to keep.**
- The privacy policy says the developer collects nothing. Opening YouTube outside the app keeps that true. A YouTube
  player inside the app brings Google's tracking into it, which would need a privacy policy update and a new answer on the
  Play data safety form, so the plan links out.
- The app is in 8 languages and Grix speaks English. Text from Grix needs translations, or stays English with a note.
- No numbers in the app from the show that the app doesn't already verify: the episode card shows the same headline the
  episode was checked against.
- An app release goes through the usual signed update and Play release, with screenshots for Kevin first.

**Suggested first update:** pieces 1, 2 and 3 together, then 4. Pieces 5 and 6 wait for item 28 and for Kevin's call.

**Open questions for Kevin.**
1. Which pieces, and in what order? (Suggested: 1, 2 and 3 first.)
2. Link out to YouTube (privacy policy unchanged), or play videos inside the app (policy and Play form change)?
3. Grix in every app language with translated text, or English-only Grix lines?
4. Grix for everyone, or an extra for people who removed ads?
5. Also on the web version of GoldCandle, or the Android app only?

#### Plan for item 51: the profession leveling calculator in the app
**What it is.** A Level up view in Explore > Markets, next to Crafts. WoWCraft (wowcraft.io, looked at Dec 25) is the example
Kevin gave: skill range in, ordered crafts and total cost out. GoldCandle's is its own: our design, our hourly Blizzard
prices and recipe data built from the game's tables. Copy no text, layout or data from WoWCraft.

**Built Dec 26, 2026 (PR 450, merged).** Explore > Markets > Level up, next to Crafts.
- Data: `src/data/leveling.json`, written by `collector/build-leveling.ts` (2,398 recipes with yellow and grey skill, 176 of them
  enchants; how to run it is in docs/DATA.md). `src/data/recipes.json` and the Crafts list are unchanged.
- Where recipes are learned: `collector/recipe-sources.txt`, read Dec 26 from Warcraft Wiki's WoW Forever recipe pages (CC BY-SA 4.0,
  credited in the app). It names 442 trainer or starter recipes with their skill, and which recipes merchants sell. 125 of those
  have a known recipe item, so a price; the rest have no recipe item in the app's data.
  Merchants' names and places are in for the 27 recipes that the cheapest routes bought on Dec 26 (`src/data/recipeMerchants.ts`).
- Route: `src/lib/leveling.ts`, the addon's method plus a tidy pass that drops a recipe used for a few points only when that is
  cheaper or costs at most 0.2% more. `tidy: false` gives the addon's own route (tested).
- Also in: rank training in the total (5s, 50s, 5g, from players' WoW Forever guides; the books and quests of Cooking, First Aid and Fishing with who has them), making
  bolts, leather and powder yourself when cheaper, using up what earlier steps made, what a merchant pays for the crafts,
  7-day average prices, what the leftover crafts could bring on the auction house (at most one day of sales each, after the cut),
  what the list's materials cost on each of the last 30 days, and "only N listed" where the house holds less than the list needs.
- The copied line is `GC1;<name>;<item id>x<units>@<most copper each>;...;#<items>`, agreed with the addon side
  (`docs/GOLDCANDLE_LIST_FORMAT.md` in the Guilded repo). The most to pay is today's price plus 10%.

**Every profession, built Dec 26 (PR 455, merged).** WoW Forever has nine primary and three secondary professions
(Icy Veins and Warcraft Tavern list the same twelve; the game's recipe tables hold no other, only the rogue's Poisons, a class skill). Jewelcrafting, Inscription and Archaeology
aren't in it.
- Mining: smelts bought ore from 1 to 140 and 155 to 185, where a smelt gives points, and says what to mine for the rest; one tick
  turns it into a mining guide only. Herbalism, Skinning and Fishing: what to gather, from which skill, where, for the player's side,
  with today's price, the beast level a skill can skin, the skill that loses no fish, and the lure to buy.
- Facts and sources: `src/data/gathering.ts`, `src/lib/gathering.ts`. How many nodes, beasts or catches a point takes is in no
  source, so the app says so and gives no number. Zone and beast names are in English in every language.

**Still to do.** Trainer prices (ranks of the gathering and secondary professions included) and the other merchants (seen in game: the addon records both, so they can come from its saved
data); reagent counts of enchants after the Dec 16 hotfixes (8 of 56 Enchanting recipes that make an item had changed, all above skill
225; five enchants the routes use, two of them above 225, match Wowhead's WoW Forever pages); disenchanting the results; French
names of the enchants trainers teach (they show in English); backup crafts and the recipe
choice on the addon's own Level up page (GL3).

**What the player picks.** Profession (Alchemy, Blacksmithing, Cooking, Enchanting, Engineering, First Aid, Leatherworking,
Tailoring), current skill and goal, up to 300. Region, realm, faction and price type (market or lowest buyout) come from the
app's settings. Where to buy recipes (Kevin, Dec 25: "option to buy vendor recepies or the recepies at ah for level up"):
vendor, auction house, or whichever is cheaper (the default), for the whole route and changeable on any one recipe.

**What they get back.** Steps in order (craft this, about how many, from skill X to Y, expected cost), a stop at 75, 150 and
225 to train the next rank, each recipe to buy with its source and price (counted once), the total with recipes included, and
one shopping list that says merchant or auction house for each material and recipe. Kevin, Dec 25, on what else it needs:
"with a couple options if one craft is not working? and a wuick way to buy everything that is needed at AH with the addon like
the tsm sesrch string and buy the proper quantities". So:
- **Backup crafts.** Each step shows the next two cheapest crafts that still give points there, with how much more each costs.
  One tap swaps it in, and the rest of the route, the total and the list recalculate. Reasons to swap: materials not listed or
  too dear, a recipe you can't get, or a craft that has stopped giving points.
- **Buy it all with the addon.** A Copy for GoldCandle button puts the auction house part of the list in one line of text (item,
  how many, the most to pay each). Paste it into the addon at the auction house. The copy has to be made on the computer that
  runs WoW, so this works best from the web version of the app. See "Buying the list in game" below.

**What GoldCandle already has.**
- App: hourly prices for every house, merchant prices for trade supplies, material cost per craft with missing prices named
  (`src/lib/crafting.ts`), 2,318 recipes that make an item, what a merchant pays for an item (in the tooltip files), and
  auction prices for the recipe items ("Pattern: ...", "Recipe: ...") seen on each house.
- Addon (Guilded repo): a working Level up route from the character's rank (`addon/GoldCandle/Learning.lua`, `ns.levelRoute`),
  its skill-up estimate (`Crafting.lua`, `ns.skillChance`) and a disenchant table (`Disenchant.lua`). Reuse the method, so the
  app and the addon agree. It already takes the cheapest of trainer, vendor and auction house for each recipe
  (`ns.recipeSource`) and counts the price once, but has no switch to choose.
  The app's version is for planning away from the game, for any profession or skill.

**What is missing.**
- The skill where each recipe turns yellow and grey. It is in SkillLineAbility (`TrivialSkillLineRankLow` and `High`), a table
  `collector/build-recipes-wago.ts` already downloads, so the builder only has to keep it.
- Enchants. The app's file leaves out recipes that make no item, and 180 of the addon's 261 Enchanting recipes are enchants.
- Which recipe item teaches which recipe. The game's tables should link them (ItemEffect, which the collector already reads
  for tooltips); the addon matches by name. A recipe item's own requirement also gives the skill needed to learn it.
- Which vendors sell a recipe. The tables and Blizzard's API don't say, and the purchase price Blizzard gives is no proof: it
  exists even for items no vendor sells. The addon records vendors as you open them (price, who, zone, limited stock), but
  that stays on the player's PC, so the app has none of it.
- The skill and price of recipes taught by trainers, also only seen in game. The addon guesses 15 points under yellow when it
  doesn't know.

**First version.** Materials plus the recipes you buy, with nothing taken off for selling the crafts.
1. Add yellow, grey and the enchants to the recipe file, without putting enchants in the Crafts list.
2. For each skill point, pick the recipe with the lowest material cost divided by its chance to give the point. Use the addon's
   estimate: certain below yellow, then falling to zero at grey. Say on screen that the number of crafts is an estimate.
3. Vendor, auction house or cheapest for recipes. The auction price is live. The vendor option shows only for recipes on a
   checked list (item, price, vendor, zone, faction, limited stock), kept in the repo like `collector/vendor-reagents.ts` and
   started from what the addon has recorded. A recipe with no price from the chosen source is left out of the route, and the
   screen says so and offers the other source. A recipe that no item teaches is taken as learned from a trainer: it stays in
   the route, marked that way, with its price not counted yet. Spread the recipe's price over the points it can give, as the
   addon does.
4. Skip a recipe with an unpriced material, and let the player untick any recipe they can't get or tick one they already know
   (then it costs nothing); the route recalculates.
5. Two backup crafts per step, from the same ranking as step 2. A craft with an unpriced material is never offered.
6. Shopping list for the whole route or only up to the next training stop (75, 150, 225), so a swap later wastes less. Saved as
   a watchlist in one tap, and copied as text for the addon.

**Buying the list in game (addon work, Guilded repo, GL1 to GL3 in its `ROADMAP.md`).**
- Already there: Level up queues its own route, and Shopping > Buy at the house searches what the queue still needs, less what
  your characters hold, at up to 10% over market. Named shopping lists (`/gc list`) hold an amount and a top price per item, but
  items are added one at a time. The TSM import brings over groups and prices, not a pasted search.
- To add: a paste box that turns the copied line into a shopping list; buying that stops at the amount wanted (today a recipe
  or gear can show every listing under the top price); a warning when a list is over the addon's own spend limits (200 of an
  item and 100g a scan unless changed); and the same backup crafts and recipe choice on the addon's Level up page.
- **Clicks the player still makes.** WoW doesn't let an addon buy by itself: a purchase has to start from a click or key press.
  So: Copy in the app, paste in the addon (an addon can't read the clipboard), one click to search the list, then for each
  material two clicks on the same button (buy, then confirm the final price), and one click for each recipe or other item
  sold as a single listing. Each material is bought in one go, across several sellers. Merchant goods stay a separate list.
- The line is GoldCandle's own format. A second button for TSM's search box can come later, once its exact format is checked
  in game.

Done when: tests cover the skill-up estimate, the route and the shopping list; the same prices and the same allowed recipes
give the same route as the addon's method with merchant resale left out; switching the recipe source or a craft changes the
route, the total and the list; the addon reads back exactly what the app copied; it works offline from saved prices and in
every app language.

**Later, in this order.** Cost after selling to a merchant, disenchanting or auctioning the results (after the house cut, and
only as many as the house really sells per day); training costs in the total; making bolts, bars and leather
yourself when that is cheaper; 7-day average prices for a steadier plan; what a full 1 to 300 costs, week by week.

**Still unknown, check before building on it.**
- Skill-up chances in WoW Forever: the yellow to grey curve is an estimate, in the addon and on WoWCraft alike. The
  addon could count real skill-ups to test it.
- WoWCraft lists a "Working Overtime" bonus that raises skill-up chances. Confirm it in game before adding it.
- Which recipes need a placed camp station.
- Training costs per rank: known since Dec 27 for all twelve professions (5 silver, 50 silver and 5 gold at trainers, 1 gold for
  a book; sources in `src/lib/leveling.ts`). What a trainer asks for each recipe is still only in the addon's saved data.
- Big shopping lists push prices up: the total uses one price per item, so it is a low estimate when little is listed.

### Phase 6: Kevin's Dec 21 notes and an outside review
Kevin watched the Dec 20 shows (Dec 21, about 3:40 UTC). An outside review by Gemini and ChatGPT of the two newest public
Shorts (Truesilver Transformer +99% and the Pristine Scale faction show) was checked claim by claim; only what held up is
listed as a problem. Its late-start complaint is about shows posted before item 1 merged (PR 213), so it is not repeated here.

- [x] **30. Arms that bend like rubber.** Zip's "present" pose lifted his elbow above his shoulder, so the sleeve bent like a tube. Every standing pose now keeps the elbow below the shoulder or is nudged until it does, "present" and "both hands" reach at chest height, and keys keep one quaternion sign. Who: Claude. Size: M. Status: done, merged Dec 21 (PR 224) after Kevin's yes.
- [x] **31. Grix's hands rest on the desk.** They floated about 5 cm above it. The resting pose is now measured from the desk top: palm about 1 mm over it, fingertips touching. Who: Claude. Size: S. Status: done, merged Dec 21 (PR 225) after Kevin's yes.
- [x] **32. Charts on the index cards.** The GoldCandle 100, raid prep index and alchemy mats cards show a line of the index over the day or week from the published hourly series (`index/113.json`), only when that series gives the card's exact start and end figures. Cards without a published series keep their bars. Who: Claude. Size: M. Status: done, merged Dec 21 (PR 222) after Kevin's yes.
- [x] **33. The card number is the spoken number from the first frame.** The big figure counted up from 0, so a paused frame read +94% while Grix said +99%, and -28% for -29%. The card now shows the published figure from its first frame. Who: Claude. Size: S. Status: done, merged Dec 21 (PR 226) after Kevin's yes.
- [x] **34. Less on each data card.** One item, one big number, readable on a phone at a glance; the small print moves out or grows. Both reviewers asked for it. Who: Claude; ChatGPT can mock layouts (brief B). Size: M. Status: done, merged Dec 21 (PR 231) after Kevin's yes.
- [x] **35. A trader verdict from Grix.** Both reviewers want Grix to end a story with "sell now / wait / skip". That is buying and selling advice, which `media/AI_HANDOFF.md` forbids and YouTube's rules warn about for AI hosts. A version that stays factual could say where today's price sits against the item's own week (for example "lowest this week"), from verified data only. Who: Kevin decides; Claude builds the factual version if he wants it. Status: done, merged Dec 21 (PR 232) after Kevin's yes.
- [x] **36. A shorter app plug.** The sign-off takes about 5 s; the reviewers suggest about 2 s on screen with the app link in the description. The YouTube description belongs to the show names work (PR 221). Who: Kevin decides the words; Claude builds. Size: S. Status: done, merged Dec 21 (PR 233) after Kevin's yes.
- [x] **37. 25 to 35 second episodes.** Both reviewers suggest it. It is a format change on top of item 5 (PR 215, 45 s faction and weekly shows): fewer stories per show, or more shows a day. Who: Kevin decides. Status: done, merged Dec 21 (PR 234) after Kevin's yes.
- [x] **38. Varied story sentences.** Item 18 varies the banter; the story lines from `media/produce.py` still use one sentence shape per card ("X is up N percent in 24 hours, now ..."). Give each card two or three shapes around the same verified figures, picked like the banter, with the existing number checks. Who: Claude. Size: M. Status: daily and weekly done, merged Dec 21 (PR 230). Raid prep, alert and news lines: in progress Dec 21. Done: merged Dec 22 (PR 252) after Kevin's yes.

### Phase 7: shows always go through (Dec 22)
Kevin asked that shows always finish and post (Dec 22, about 01:17 UTC). Five shows stalled from Dec 18 to Dec 22, most often
because a render part hung while installing system packages, and twice because a merged change broke every show. Fixed and
merged Dec 22 with Kevin's yes: PR 274 (a part without frames is rendered again in the same run, system packages from a
per-image cache, actionlint and every studio3d/media test on each pull request, render alerts close once the show posts or
after 3 days), PR 275 (`goldcandle-status.json` on R2: what posted on YouTube, TikTok, Instagram and Facebook) and
owner-dashboard PR 11 (real show names, all four socials, no stale cards, no TikTok card while Buffer posts), deployed Dec 22
02:29 UTC by the PC session. A test show from the new code (run 50949152129) went through end to end. Left to check:

- [x] **39. Watch the first real redo.** The redo path (`redo` and `render-again` jobs in `goldcandle-studio3d-show.yml`, `studio3d/render_redo.py`) has not met a real failed part yet; no part failed in the test show. When one does, check that the run lists it, renders it again, composes and posts, and that the render watch neither restarts nor reports it (`render_watch.decide` skips runs whose publish succeeded). Who: Claude. Size: S. Status: open. Done Dec 23: the first real redo came in private test run 51250960510 (branch claude/goldcandle-studio-test-combo, 26 parts): parts 20 and 22 were cancelled when their GitHub machines dropped, `redo` logged "24 of 26 parts delivered their frames; redoing 2", both `render-again` parts rendered, and compose made the show. Publish was skipped only because it was a branch test (publish runs for scheduled runs on main). The render watch never looks at branch or hand-started runs (`render_watch.watched`), and on main it skips runs whose publish succeeded.
- [x] **40. Package cache is used.** The first render part on each new GitHub image downloads from Ubuntu's mirror and saves the files (`studio-tools/debs`, cache key `render-debs-v1-<image>`); later parts should log "System packages installed from the kept copies". Check one show's part logs; if they still download, see `studio3d/ci/setup.sh`. Who: Claude. Size: S. Status: open. Done Dec 23: in run 51275543594 every render part logged "Cache hit for: render-debs-v1-ubuntu24-20261129.29.1" and "System packages installed from the kept copies".
- [x] **41. Dashboard screen tests.** The Playwright UI tests in owner-dashboard (`tests/*-ui.cjs`, `tests/ui-smoke.cjs`) could not run in the cloud session (no browser). Run them on the PC once and fix anything the hidden TikTok card or the new social cards broke. Who: Claude (PC session). Size: S. Status: open. Done: they run on GitHub with every change to the dashboard (`.github/workflows/dashboard.yml` there) and pass.
- [ ] **42. Check the dashboard shows the next show right.** On the next alert or daily, the "being made" card should show the real name and YouTube title (from the run's `Show:` job), and the posted list should show YouTube, TikTok, Instagram and Facebook. Who: Kevin looks, Claude fixes. Size: S. Status: open.
- [x] **43. Release times and the show queue (Dec 22, live).** Kevin asked (Dec 22, about 02:59 UTC) to stagger the shows around raid nights and peak viewing, to see the shows waiting in line, and for the dashboard to list only real problems. Built: Trading-Wow PR 280 (`media/release.py`: shows render when their data is ready and go public at set Toronto times, raid prep 4:30 PM, daily 6 PM, weekly Tuesday 8 PM, faction show Sunday 7 PM, alerts and news at once; switch `GOLDCANDLE_RELEASE_TIMES=off`; the catch-up job posts at the time; `show-queue.json`; old render alerts close through the run's plan) and owner-dashboard PR 12 ("Waiting in line", start and public times, stopped shows only while their alert is open). Merged Dec 22 09:38 UTC on Kevin's "Merge both" (Trading-Wow 56d3751, dashboard 952dd01). Dashboard deployed 09:43 UTC by the PC session (Cloudflare version 40a90780, A1 files copied, old copies kept as `.before-952dd01`). The shows feed (dispatched 09:50 UTC because the :47 schedule lagged) wrote `schedule`, `release_times`, `queue` and `render_minutes` to goldcandle-status.json: daily starts 7:30 AM and goes public 6 PM, raid prep 12:30 PM and 4:30 PM, weekly Tuesday 10:30 AM and 8 PM, faction show Sunday 12:30 PM and 7 PM. Left: (a) check today's daily goes public at about 6:00 to 6:10 PM Toronto on YouTube, TikTok, Instagram and Facebook, and that the catch-up job posted it, not the show run; (b) `render_minutes` only had `alert` (32) on Dec 22, because recent runs of the other kinds failed or were re-runs, so the dashboard uses its 75 min default for them; check it fills in after a few good runs; (c) the first AUTO plan run writes `show-queue.json`, check the "Waiting in line" box then. Who: Claude. Size: S. Status: live, checks left. Dec 22 later: Kevin asked again for fresh figures ("some information will be out of date"), so PR 317 (merged on his "Merge 317") moved the times: daily 11 AM and raid prep noon (raid prep now starts 9:30 AM, after the daily), faction show starts 4:30 PM and airs 7 PM, weekly Tuesday 8 PM unchanged. Dashboard fallback in owner-dashboard PR 14. Check (a) now means today's or the next daily going public right when its render ends (11 AM had passed) and at 11 AM from Dec 23. Done: merged Dec 22 (PR 280, times moved in PR 317) after Kevin's yes. The checks listed above are left. Dec 23: Kevin asked for the weekly to go out a lot sooner (it finished about 2 AM and would have waited until 8 PM), so the set times are dropped: regular shows post when finished, held to 7 AM Toronto in the night (merged Dec 23, PR 346; owner-dashboard follow-up reads `release_rule`).
- [x] **Install steps can't hold a show (Dec 23).** The price alert's plan job sat 59 minutes in a plain `apt-get` step (run 388, alert 405), and the check before it 26 minutes (run 378), so every show behind them waited. `media/ci/apt_install.sh` gives each try a time limit and tries again; the live show and 3D episode jobs use it, tested in `media/test_apt_install.py`. Who: Claude. Size: S. Status: merged Dec 23 (PR 408) on Kevin's word. Seen Dec 24 and 25: it held run 453 (13 minutes, then installed) and ended run 484 after 15 minutes instead of an hour; the next item removes the download. Done: the item below removed the download itself.
- [x] **Show jobs keep their Ubuntu packages (Kevin asked about alert 436, Dec 25).** Live show run 484 (5:06 AM Toronto) failed because Ubuntu's mirror stalled through all three tries of `media/ci/apt_install.sh`, about 15 minutes; run 453 the day before got through in 13. No show was due in run 484 and the render watch's restart worked a minute later. The render parts already install from kept copies (item 40), so the plan, prepare, stage, stills and compose jobs now do too (`.github/actions/kept-packages`), and the code checks as well. Who: Claude. Size: S. Status: built Dec 25 (branch `claude/goldcandle-kept-packages`), merge on Kevin's word. Left: check the first show after the merge logs "Installed from the kept copies" in its plan job. Done: merged Dec 25 (PR 437). Seen Dec 31 in a live show run's plan job: "Installed from the kept copies".
- [x] **The app's episode list survives a YouTube outage (Kevin asked about a failed run, Dec 23 night).** "GoldCandle shows feed (app episode list)" fails whenever YouTube's public channel feed answers with an error (HTTP 503 in run 51539256820). On Dec 24 it failed 15 times between 01:56 and 07:48 UTC, with good runs in between, and every finished run from 08:07 to 10:07 UTC passed; the nights of Dec 22 and 23 had failures too. The posting of shows doesn't use this list. A fix is in PR 416 (branch `claude/shows-feed-youtube-outage`). Who: Claude. Size: S. Status: PR open, merge on Kevin's word. Done: merged Dec 24 (PR 416); no failed feed run from Dec 25 to 31.

### Phase 8: sound and set (Dec 22)
- [x] **43. Softer goblin sound (Kevin, Dec 22: "the intro jiongle is a bit agressive", picked "A: Counting house").** Built in PR 276: the counting house opening (padded bell, lute over a squeezebox, coins) about 2.5 LU under the voice, gentler turns, coins, alarm, sign-off and bed in `media/goblin_audio.py`. Left: merge PR 276 on Kevin's word, then listen to the first real show with Grix's voice (the samples used a plain stand-in voice) and adjust `INTRO_GAIN` if the opening is too quiet or too loud. The two openings he didn't pick (`harbour_horn`, `tinker_box`) stay in the code (`GOLDCANDLE_INTRO`); `GOLDCANDLE_SOUND=classic` brings back the Dec 19 set. Samples: /mnt/project-files/goldcandle-audio-2026-12-21/. Who: Claude. Size: S. Done: merged Dec 22 (PR 276) after Kevin's yes.
- [x] **44. A goblin broadcast studio, placed by camera (Kevin, Dec 22: "an actual Goblin broadcasting studio", "analyse the camera angles", "maybe more angles").** Built in PR 282 (branch `claude/goldcandle-goblin-studio`): `studio3d/goblin_studio.py` (closed room: walls to a timber ceiling with a brass studio lighting rig; riveted iron arch with a gear keystone around the screen wall; a round vault door behind Fenwick's seat and a harbour window behind Mags's, placed from ray casts of their shots; ON AIR box; brass compass inlay in the floor; cargo only in the back corners; wall lamps; the Dec 21 floor sacks, portholes and ship's wheel removed; valves and lanterns moved off Grix's head), `studio3d/show_shots.py` (STAGE_WIDE always frames 4.5 m of set, which fixes the solo show's "wide" that sat 1.7 m from Grix; new ESTABLISH for the open, TIGHT for the verdict, OTS over Grix's shoulder for the toss to an anchor at the wall; `GOLDCANDLE_SHOTS=classic` and `GOLDCANDLE_GOBLIN_STUDIO=0` switch back), desk_life's press and balance out beside the desk wings, and `studio3d/set_lab.py` + `studio3d/ci/set_lab.sh` (the whole stage with clay stand-ins, quick stills of every camera, Blender only). Stills: /mnt/project-files/goldcandle-studio-2026-12-22/. Who: Claude. Size: L. Status: merged Dec 22 (PR 282) on Kevin's word.
- [x] **45. Check the studio with the real anchors.** The set lab uses stand-ins; a look run (`goldcandle-studio3d-show.yml`, reuse_run) renders the real Grix and Zip. Check the tight shot's framing on Grix's real head, that the verdict cut lands on TIGHT, that OTS_zip keeps Zip's face clear of Grix's ear, and the render time per frame with the ceiling and rig (no new lights, about 19k faces). Who: Claude. Size: S. Status: done Dec 22: private raid show with the real Grix and Mags (run 51085389166, 32 s, 720p) rendered with every camera check passing; the crane, the two-shot with the wall run down, Mags's close-up, the verdict tight and the sign-off pull-back all read right. Zip's real shots still unchecked (no alert story on Dec 22).
- [x] **46. Zip's wall shots start in a bad place.** CLOSE_zip and THREEQ_zip used to stand about 5 m out, so their line to the wall ran through the seated anchors and show_stage's check moved them 1.1 m and 1.4 m in every team show. `show_shots.wall_singles` now stands both between the desk and the wall on short lenses (28 and 30 mm): nothing between camera and Zip, charts behind, and the set lab's team show moves neither. Who: Claude. Size: S. Status: done, PR waiting for Kevin's word.
- [x] **47. Seated two-shots.** `show_shots.pair` puts TWO_mags and TWO_fenwick on the line from the pair's middle to the curved desk's centre (both anchors face it), 40 mm, the pair filling about 72 percent of the width: both faces three-quarter on, the other side of the desk out of frame. Who: Claude. Size: S. Status: done, PR waiting for Kevin's word.
- [x] **48. Light the studio like a studio.** Two warm spots from the rig graze the arch columns, and the harbour window throws a soft sunset edge on the right-hand seat (no shadow from that one). Three lights; `GOLDCANDLE_STUDIO_LIGHTS=0` leaves them out. Who: Claude. Size: S. Status: done, PR waiting for Kevin's word; render time checked in item 45's test show.
- [x] **49. Goblin gestures for the anchors.** In the spirit of the game's emotes, original and on their own rigs. Checked Jan 2, 2027 against the code, some forty kept show timelines and the current scripts; what really happens on air:
  - **Already on air:** Mags thumps the desk and Fenwick turns his monocle (`show_habits.py`, one habit a show); Zip points at the viewer and turns a palm to the chart; a shrug on a fall of 10% or more in a two-shot, on a reaction to a falling price, on a wrong call and on some banter; a cheer on a 25% gain in the hook and on big good news. All from `show_emotes.py`.
  - **Exists but seldom seen:** the hand rub came second in a rising hook (Dec 24 and 25); since the spoken hello went (Dec 28) the hook is too short for it, so it is left to the banter in longer shows, and a jump gets the fist pump (10%) or a point (30%). The sign-off has no cheer: it is the coin flip, else a wave, a two-finger tip, a salute or a point with a wink (M8). Both left as they are.
  - **New (`studio3d/more_gestures.py`):** (a) **the coin bite**: on a call to sell, Grix checks a coin between his teeth at a breath in the line, looks at it and puts it away; every other show of a kind, the others keep his push at the glasses. That call plays on his usual close-up, because on the tighter one his mouth sits on the market wire. The coin hangs on his thumb tip, so it can't fly without the hand, and `coin_check.py` watches it too; if the hand can't reach his mouth cleanly the move is left out. (b) **Zip's tap**: the index finger goes out to the screen wall and taps twice as he opens his story, every other show; the others keep the pump, the facepalm or his open palm. It is an air tap, about 25 cm in front of the glass, which his own camera can't tell. (c) **A shrug at a flat market** (index under 1%): only where he is seen, so on an index card with a cut back to him; today's short dailies rarely have one.
  - **Zip's tap is off** until it looks right: in the still his hand hangs in front of the glass and the wrist reads bent. `GOLDCANDLE_ZIP_TAP=1` turns it on.
  - Off: `GOLDCANDLE_MORE_GESTURES=0` (the show as before). Render cost none. Who: Claude. Size: M. Status: built as a draft, January 2, 2027 (Kevin: "do the show"); waits for his yes. Look at: the coin at his teeth and Zip's finger (stills in `goldcandle-show-ideas-2027-01-02`), then the first alert or daily with each.
  - Script-work note (PR 296) that landed on item 46; it belongs to the script item of the same number further down: **Dec 22 (Kevin: "do all these"):** the free path is the paste flow, with nothing installed: `script_ai.py brief --part <list>` prints a prompt for ChatGPT or Gemini on the web (23 ready prompts in Kevin's project files, `goldcandle-scripts-2026-12-22/prompts/`, with HOW-TO.md), and `script_ai.py vet --part <list> --file reply.txt --save` keeps only parts that pass, in `studio3d/line_parts_extra.json`, which `line_bank.py` loads. Guide: `media/NEW_LINES.md`. Ollama and a Gemini key stay optional for later (both need Kevin's yes). Status: built, PR open.
  - Script-work note (PR 296) that landed on item 48; it belongs to the script item of the same number further down: **Dec 22:** done for what the scenes already carry: the index card's aside follows the sector its own line says moved most ("Herbs moved most" -> herbalists), the herb index card is herbs, and Darkmoon cards ("Five of Portals") get a card collectors' bank. Mags naming the next raid night still needs a raid schedule source. Status: built, PR open.
  - Script-work note (PR 296) that landed on item 49; it belongs to the script item of the same number further down: **Dec 22:** a part list can now grow through the checker (`line_parts_extra.json`, first batch of 96 parts by Claude through the same gate: about 5,400 lines in all). Zip and Mags now say their reply in a Short when it fits (flag `quick`), and every extra line that was cut first comes back when the trimmed show still has room, never in place of a story (`test_show_lines.test_extras_go_before_news` compares every show with its no-extras version). Status: built, PR open.
- [x] **50. A real crane move on the establishing shot.** ESTABLISH moves in toward the desk and down over its segment (about 1 m, eased; `show_shots.crane`), a real 3D move so the set's depth shows; show3d's 2D camera life still adds its drift. Who: Claude. Size: S. Status: done in PR 282; check it in the first sample clip.
- [x] **P6 (audit Dec 22). The opening crane lands on Grix.** It ended on the room with Grix about 8 percent of the frame height while he said hello, and the bottom quarter was empty floor under the app's buttons. `show_shots.crane_end`: the crane now comes in along its own line and lands 4.4 m from Grix's head, a metre above him, his head at 42 percent of the height (above the captions), Grix about a fifth of the frame, the desk front at the bottom; focus rides the move. With seated guests it stops far enough out to keep every head in frame (about 11 percent in the set lab's team show). Who: Claude. Size: S. Status: done, PR 294 waiting for Kevin's word.
- [x] **P8 (audit Dec 22). Heads off the lit screen wall.** Seated anchors' heads sat on the busy, lit charts. Moving the camera can't clear them (the charts run from 1.9 to 3 m high right behind every seat), so, as in a real studio, the wall runs down: `show_shots.wall_dimmer` keys every glowing material on the wall's screens, tickers and chart text to 30 percent on seated anchors' singles, three-quarters, tights and two-shots, full on the room shots, the over-the-shoulder and Zip's wall shots (wall-only copies where a material is shared with the desk monitors; constant keys at the cuts, so nothing changes on air), and two-shots shoot at f/2.2 so the charts go soft. Who: Claude. Size: S. Status: done, PR 294 waiting for Kevin's word.
- [x] **P9 (Kevin, Dec 22: "is it possible to have camera zooms like real tv news broadcasts?"). Real TV-news camera moves.** `show_shots.tv_moves`, keyed on the 3D cameras after show_stage's checks, so they cost no render time and lose no sharpness: an anchor's close-up and three-quarter shot push in slowly while they talk (6 percent of the distance) and punch in quickly (another 8 percent in half a second) when the first number of the beat is said; the verdict's tight shot starts a little wide and settles in; two-shots and the room shot drift in; the last close-up of the sign-off pulls back 30 percent (less if that would bring anyone else into frame). Every move runs along the line from the camera to the head, so the head stays where it was in frame and focus follows; the crane, the over-the-shoulder and the old fixed cameras keep their own. show3d's 2D camera life still adds its small push and drift on top. Who: Claude. Size: S. Status: done, PR 294 waiting for Kevin's word; first look in a private raid show.
- [x] **P10 (Kevin, Dec 22 evening: "make sure the camera angles and camera movement match professional news broadcasts").** Compared with how newsrooms shoot (robotic pedestals lock off on the anchor's read and move only with a reason, slowly), the Dec 22 test show differed in six ways, each fixed in `studio3d/show_shots.py`: (1) 6 of 9 shots moved, so the hook and the first shot of each story now push in, and every other single, two-shot and room shot holds still; (2) the punch-in was 8 percent in half a second, a snap zoom, so it is now a 5 percent lean over 1.5 s, at most 5 percent a second; (3) the opening crane travelled 2.5 to 4.2 m in about 3.6 s, so it now starts nearer on the same line and averages at most 0.7 m/s; (4) the sign-off flashed the room for 0.6 s, so it now opens on Grix and pulls back 45 percent to a wider goodbye, and no shot is shorter than 1.5 s (`tidy_cuts`); (5) the verdict's tight shot cut off the top of Grix's head, so it is now 65 mm with the whole head under the top band; (6) show3d's 2D push and sway stacked on the 3D moves, so they stay off when the newsroom cameras move (`moves3d` in shots.json). `GOLDCANDLE_SHOTS=classic` keeps the Dec 21 behaviour. Who: Claude. Size: S. Status: PR open, waiting for Kevin's word.
- [x] **P11 (Kevin, Dec 23: "I dont understand the arch and background to our decor that hides the screens, research bloomberg and other famous tv decors").** Research: Bloomberg (big LED walls behind talent, thin off-white frames dividing the wall, a header element with a large panel, a curved desk with lit reveal lines, a city view), CNBC Squawk Box (video panels cover the pillars, monitors on the desk, a window onto Times Square), Sky News (one big curved video wall). What hid our screens: the proscenium columns stood right in front of the two tower screens, the arch crossed the header, and lanterns, steam and two notices hung over the charts. Step 1 (PR 345, `GOLDCANDLE_STUDIO_SET=clear`, default; `arch` keeps the Dec 22 set): no arch or columns; one riveted header beam above the header display with the gear and candle in its middle and the ON AIR box on top; lanterns and notices moved to the angled walls; steam left out. Stills: /mnt/project-files/goldcandle-studio-2026-12-22/round4/. Step 2 (Kevin, Dec 23: "All three together", same PR): (a) the seamless wall: the wood between the screens is a deep black glass, the screens get thin brass frames, and the copper pipe and valves across the charts are gone (`seamless_wall`); (b) tall portrait market screens on both angled walls beside the main wall, CNBC pillar style (`side_screens`, pictures painted in code by `studio_pictures.ticker_column`); (c) a big 2 x 2.15 m window onto a goblin harbour town at dusk on the right angled wall, with stilt huts, dock cranes, a two-masted ship and a round airship (`big_window`, `studio_pictures.harbour_dusk`, original drawing). The vault door and the window moved out to 2.45 m along the angled walls to make room; the side walls' lamps now face into the room (they had been inside the wall). Set lab: every camera passes. Who: Claude. Size: M. Step 3 (Kevin, Dec 23 late, an inspiration picture "GoldCandle News, the Goblin Trading Floor"; same PR, `GOLDCANDLE_STUDIO_SET=floor`, now the default, `clear` keeps step 2): a heavy bolted brass frame round the screen wall and an emerald crystal on the header beam (`screen_frame`); copper pipes along the top turning up into the ceiling, two pressure gauges, gears and vent stacks above the screens (`overhead_machinery`); glass-fronted cases of auction goods on both angled walls (ore, gold bars, potions, gems, cloth, leather, coin bags) with green lanterns on top, in place of the tall side screens (`display_cases`); tall arched windows onto the harbour town on both angled walls, in place of the vault door, each with a green banner and a gold candle (`arched_window`); a golden candlestick emblem on the desk front (`desk_emblem`); a polished round platform with a brass rim under the desk and seats (`round_platform`). Our own models in code, nothing copied from the picture. Set lab: every camera passes. Who: Claude. Size: M. Status: done, merged Dec 23 after a private raid test show (GitHub machines only) passed every camera check with faces visible, no clipping and readable screens; Kevin had approved merging overnight.

### Phase 8: the anchors, Dec 22 overnight
Kevin, Dec 22 (overnight): "a perfect and polished show that looks professionally made ... more animations all in WoW
reference". Items here are labelled A1, A2 ... so they never clash with the numbers other overnight sessions add.
Review of the shows of Dec 21 (stills of the posted daily and of the stage scenes, `studio3d-anchor-blends` branch):
heads melt into the dark wall, eyes are dull in wide shots, Fenwick's white brows read as tubes, the team had five arm
moves for everything, Grix's and Zip's fingers were stretched, and the guests sit low behind the curved desk with their
hands floating over it.

**Fast look-dev without the render machines.** `.github/workflows/goldcandle-anchor-blends.yml` copies the finished
stage scenes of chosen show runs (self-contained, textures packed) to the `studio3d-anchor-blends` branch. On any Linux
or Windows box with Python 3.11: `pip install bpy==4.5.18` (Blender 4.5 as a Python module, the pinned version), join the
`.part-NN` files with `cat`, then open a scene and render a 360 px Cycles still in about 10 s on 4 CPUs. Rendering the
stage passes again on a saved scene (emotes, finish) needs no MPFB and no GitHub runner.

- [x] **P12 (Kevin, Dec 23 morning, on the merged trading floor: "I really dont like it, it looks AI made with unclear background, shapes that dont really represent anything except confusion as to what they are, we need to create a replica of the image i sent you to the best we can")** New set style `replica`, now the default (`studio3d/studio_replica.py`): the old wall of small screens and every prop that isn't in his picture leave the render (crates, barrels, coins, ticker machine, ropes, palms, lanterns, notices, cogs, side towers, desk monitors, coin press, balance, overhead rig); one big curved emerald candle-chart screen in a thick bolted brass frame with an emerald crystal cage, green lamp tubes, copper pipes, a gauge, a gear and chimney stacks on top; square brass goods panels either side (ore, potions, cloth, gold bars / gems, silver bars, a hide, a coin sack) with green lanterns and hanging lamps; tall arched multi-pane harbour windows with green banners; a big arched sky window above the screen; dark iron walls; the desk front in dark wood between brass posts with a gold candlestick cartouche; a polished dark platform with brass rings. Set lab: every camera passes. Pass 2 (Kevin chose "Keep refining"): taller screen with a chunkier riveted frame, goods panels 1.6 times bigger with glowing gold and brighter silver, brighter brass, brighter harbour windows, brass studs along the desk, a buttoned leather chair behind Grix, steam over the chimney stacks, four lantern posts on the platform. Claude test branches never render on Kevin's PC (workflow guard). Pass 3 (Kevin: "keep refining the studio, also make sure the screen in back works to visually show information or charts"): the big screen now shows the episode's own lead story, the real candles, item name, price and move built from the episode data (newsroom_trading_floor's lead screen moved onto it, 1.5 times brighter), on a plain emerald ground; flat screen so the content sits right on it. Later idea: switch the big screen to each story's chart as the show moves through its stories. Big screen shows a fixed rising chart for now (could follow the story's own prices later). Who: Claude. Size: M. Status: merged Dec 23 on Kevin's word ("Merge it") after a private test with the real anchors passed every camera check. Still open, as its own item: the big screen switching to each story's chart, and a brighter emerald look.
- [x] **P13 (Kevin, Dec 23: finish every roadmap item today; the two left open by P12)** The big screen follows the show: `studio_replica.story_screens` makes one full-size chart screen per story from the show's own beats (each story beat carries its item, price, move and hourly prices), using the newsroom's own chart builder, and switches the screen at the beats where the story changes; it is built before the wall dimmer so it still runs down on close shots. The screen turns from navy to the picture's emerald (green header, green grid, brighter backdrop, 1.6 times the glow). Without story beats (older shows) the lead story stays up as in P12. Who: Claude. Size: S. Status: merged Dec 23 (PR 383).
- [x] **P14 (Kevin, Dec 23, on the price cards: "Add it", then "Make it bigger")** The price cards already draw the item's real 24-hour price line (market_chart / line_chart), but it sat in a thin strip, smallest on the narrow card beside the anchor. The big number gives up height (104 px on the full card, 84 on the narrow one, from 124) and the line takes it: about a quarter taller on the full card, about half again on the narrow one, label inside the chart, "Prices as of" line kept. No line is drawn without real price history, as before. Who: Claude. Size: S. Status: merged Dec 23 (PR 392).
- [x] **A1. Twelve WoW-style emotes.** `studio3d/show_emotes.py`: cheer, laugh, shrug, point, rub, bow, flex, wave,
  salute, nod, clap and think, one per line on its stressed word, from the script's `emote` field (scripts PR 279) or the
  line's role. Never twice in a row, at most twice a show, never over the habit or the coin flip. Seated goblins only.
  Switch: `GOLDCANDLE_EMOTES=0`. Who: Claude. Status: built Dec 22, waits for Kevin's look at the stills and clip.
- [x] **A2. Stretched fingers.** `grix_motion.Hands.pose()` let each solve write bone scale; posted shows had Grix's
  little finger 12% long and Zip's fingers up to 18%. Every solve now keeps the bones' own location and scale. Status:
  built Dec 22, same pull request.
- [x] **A3. Edge light, eye light, brows.** `studio3d/anchor_finish.py`: a warm kicker behind each goblin's head and a
  small eye light by its own close-up camera, both light-linked to that goblin only; strand texture on the tube brows.
  Switch: `GOLDCANDLE_ANCHOR_FINISH=0`. Status: built Dec 22, same pull request.
- [x] **A4. Zip's standing emotes.** Dec 22: `show_emotes` gives standing Zip cheer, wave, salute, point, clap, bow, nod and laugh from his hanging rest. A `stand_wall.check` pass on stage run 50933073543 found salute's fingers in his brow, think's fist in his mouth and the bow's hand inside his chest; each such pose now steps its hand out of the body (`STAND_PUSH`, `_clear_body`) and the bow comes and goes by a pose held off the body (`STAND_VIA`), so every checked frame of the eight moves is clear of the wall, the floor and his body (laugh grazes one vertex on 4 of 18 frames). Think is left out standing (fist still grazes the chin); flex, shrug and rub too. Branch `claude/goldcandle-zip-standing`; stills `zip-standing/`. Still to do: a standing think, and checks on a full rendered show. Size: S. Done: merged Dec 22 (PR 312) after Kevin's yes. Think stays left out standing.
- [x] **A5. Hands floating over the curved desk.** Built Dec 22 (`studio3d/stage_hands.py`, branch
  `claude/goldcandle-guest-hands`; `GOLDCANDLE_GUEST_HANDS=0` off). Cause: each guest's rest pose comes from his own build
  desk, where Fenwick sits so far back that his hands never reach over it, so on the curved desk his fingers hung 4-6 cm
  and his cuffs 10-13 cm over the top (the Dec 21 "1 cm" was the cuffs on the back lip; his skin hands were 7-10 cm up).
  `show_stage.py` now runs the pass after the habits and emotes: a new rest pose measured against the curved desk's own
  ray-cast top (wrist reaches 13 cm in over the counter, palm flat, forearm on the rounded back edge, fingers down to the
  top), every arm key carried to it by how close that arm is to rest (gestures and emotes keep their keys), then the
  resting hands are held on the top on every resting frame while the body breathes and sways. Grix is left alone. Seat,
  desk, cameras and lights are untouched. The stage check rows gain `skin` (both hands' skin and sleeves against the
  real top), since `hands_gap` sees only Fenwick's sleeves against a flat top. Still open: the 25 "body in desk" points
  are his tie, 1.2 cm into the desk's back face under the top (seat placement, studio set work). Status: merged Dec 22 (Kevin: "Merge all three").
- [x] **A6. Emote faces.** Done Dec 22 (`show_emotes.FACE`, same pull request; `GOLDCANDLE_EMOTE_FACES=0` off): laugh squints into `Grix_Laughing`, cheer grins, think furrows, shrug lifts the brows; no jaw or viseme keys. Original note: The emotes move the body, chest and head; the face keeps the show's mood. A laugh should open
  the mouth (`Grix_Laughing` for Grix, ARKit `jawOpen`/`mouthSmile` for the team), a cheer should grin, think should
  narrow the eyes. Add them as offsets in `show_emotes`, like `show_react._add_face`, without keying the keys
  `grix_face` owns outside the emote's window. Size: S.
- [x] **A7. Grix's hair at the ears.** Built Dec 22 at stage time (`studio3d/grix_hair_ears.py`, run by
  `grix_wow_look` after it raises the ears; the look files on `studio3d-continue` stay as they are): the skin's
  hair-dark scalp paint fades off the raised ear roots and wherever no visible hair card covers it near the ears, the
  hair cards fade out within 6 to 18 mm of the ear and the lowest side cards a little higher, and each glasses temple
  arm ends 4 mm under the hair line with a capped end. Switch: `GOLDCANDLE_GRIX_HAIR_EARS=0` (or the whole look with
  `GOLDCANDLE_WOW_LOOK=0`). Stills `goldcandle-anchors-2026-12-22/grix-hair-ears/`. Waits for Kevin's look.
  Original note: The `short04` hair leaves dark grey smudges where it meets the ear roots, and the
  glasses' temple arms run through the hair to the ear. Size: S. Done: merged Dec 22 (PR 310) after Kevin's yes.
- [x] **A8. Mags.** Checked Dec 22 in a raid test show (run 51048273878, Grix and Mags, posted nowhere): his hands rest on the desk on every checked frame, his close-up is clean (no open palms at the lens) and no one passes through anyone. He got no emote in that show (the plan gave that show's moves to Grix), so his emotes are still unseen in a render. Kevin, Dec 22: "mags is a man" (he/him); his body (`news_team.py`, gender 1.0) and voice (Kokoro male blend) were already male, and the code notes that called him "her" are fixed. Size: S.
- [x] **A9. Idle life.** First step done Dec 22 (`show_emotes.idle_arrays`, same pull request; `GOLDCANDLE_IDLE=0` off): a slow 1.6 degree weight shift of the chest all show, and a short glance down at the desk now and then while someone else talks; still to do: a hand moved from desk to lap. Original note: Between lines the goblins hold still apart from breathing and a finger tap. Add slow weight
  shifts, a glance at the desk or the wall now and then, and a hand moved from desk to lap, seeded per show. Size: M.
- [x] **A10. Lip sync.** First step done Dec 22 (`studio3d/coartic.py`, branch `claude/goldcandle-lip-sync`, not merged;
  `GOLDCANDLE_COARTIC=0` brings back the old mouth exactly): every viseme cross-fades 40 ms each side of a cue boundary with
  no lag (O and U round 70 ms early), M/B/P and F/V are held shut for their whole sound instead of one snapped frame,
  the summed opening is capped at one Rhubarb shape (the old mouth went up to 1.4 on about 40% of frames), very short
  vowels open only part way, and the jaw gets a small follow-through. Same timing as the audio (tested over 60 s). All
  anchors get it (one face path). Before/after: Kevin's project files `goldcandle-anchors-2026-12-22/lip-sync/`. Next:
  phoneme timings from the script text (all 15 visemes instead of Rhubarb's 9 shapes), free and on GitHub's CPU.
  Item 20 is unlikely on the GTX 1060 (see there). Size: M. Done: merged Dec 22 (PR 306) after Kevin's yes. The phoneme step is a later item.

### Phase 8b: more moves (Kevin, Dec 22: "also plan and create more animation")
Ranked by how much they add for the work. Labelled M1, M2 ... Moves come from the story, not only the script's tag.

- [x] **M1. Big gain: fist pump.** `show_emotes` "pump": a fist yanked down to the ribs on a story or hook of 10% or more up. Built Dec 22, branch `claude/goldcandle-more-moves`.
- [x] **M2. Crash: facepalm.** "facepalm": the palm on the brow and the head tipped into it on a story or hook of 10% or more down, in the speaker's own close-up only (in a two-shot he faces the partner, so a shrug plays there). Built Dec 22.
- [x] **M3. Raid lines: chest pound.** "pound": Mags knocks a fist on his chest twice on his raid stories and replies (a raid leader rallying the guild). Built Dec 22.
- [x] **M4. Grix's call: glasses push.** "adjust": Grix pushes his glasses up by the hinge as he says "Here's my call", in his close-up. Built Dec 22.
- [x] **M5. Zip's big moves at the wall.** Pump and facepalm for standing Zip (alerts are where the big moves are), checked with `stand_wall.check`. Size: S. Done: merged Dec 23 (PR 369): standing Zip gets pump and facepalm (facepalm in his own close-up only), poses run through stand_wall's body check. Switch `GOLDCANDLE_STAND_BIG=0`. Private Blender run 51398784827 keyed Zip's pump with no body or desk problems.
- [x] **M6. Listeners react with the body.** On a crash the listener leans back an inch, on a big gain leans in (`show_react`, chest layer like the emote layers). Size: S. Done: merged Dec 23 (PR 376): the listener leans back about an inch on a crash and in on a big gain, riding on a face reaction, only in the shot. Switch `GOLDCANDLE_REACT_LEAN=0`.
- [x] **M7. Hand to lap.** One hand leaves the desk for the lap while someone else talks for a while, and comes back before his line (A9's last part). Size: M. Done: merged Dec 23 (PR 372): a seated goblin's hand goes to his lap while someone else talks for a while and is back before his own line (`_key_lap`). Switch `GOLDCANDLE_LAP=0`.
- [x] **M8. Sign-off variety.** Grix's coin flip, a wave or a salute today; add a tip of two fingers off the desk and a "see you" point at the lens, never the same two shows running. Size: S. Done: merged Dec 23 (PR 370): four sign-off moves (wave, salute, two-finger tip, a "see you" point at the lens), rotated so two shows running never match; the coin flip keeps its habit days. Switch `GOLDCANDLE_SIGNOFF_ROTATION=0`.
- [x] **M9. Fenwick's dry moves.** A slow head shake on a crash ("young Grix...") and a raised finger on a patch note. Size: S. Done: merged Dec 23 (PR 371): Fenwick shakes his head slowly on a crash and raises a finger on a patch note. Switch `GOLDCANDLE_DRY_MOVES=0`. The five moves passed a private Blender stage run together (run 51398784827, every camera and hand check clean).
- [x] **M10. Story beats on charts.** While a chart fills the screen the speaker is off camera; a quick reaction cut back to him on the figure (needs the studio's cut plan). Size: M, with the studio set work. Done: merged Dec 23 (PR 382, `show3d.react_cuts`): one cut of about a second to the speaker's own close-up 0.35 s after a chart's big figure, only when the chart has been up 1.5 s and stays up 1.2 s after, never on the chart beside the goblin; no strap during the cut, captions keep the chart's band; the cut's frames render full size. The stage camera is already on the speaker during charts, so no Blender change. Short shows (one story, its chart beside Grix) get none. Switch `GOLDCANDLE_CHART_REACT=off`.
Camera note: every move plays only while its goblin's body is on screen (`show_habits.on_screen`), and the face-touching ones only in his own close-up, so they fit the studio's cuts as they are.

### Phase 9: more to say (Kevin's Dec 22 notes)
Kevin, Dec 22: "more script and maybe ai generated script for free?", "more angles", "more animations all in wow reference",
and "add anything that stalls or we dont finish on roadmap". Camera angles are in the studio set task, the animations in
the anchors task; this phase is the script side and how the three meet.

- [x] **45. More lines, gated (Claude, Dec 22).** `studio3d/show_lines.py`: a tradeskill aside after the show's first item story, picked by the game's own item kind (`about` from `media/item_info.py`, else a plain word of the item's name such as Elixir or Bar; no kind, no aside), 12 lines for each of 11 trades; a guest's word back after Grix thanks them (long show); a reset-day hello on Tuesdays; a goblin quip when a long show has no aside. All are cut before any story when a show runs long. `show_lines.vet()` refuses digits, number words, money, buy/sell, causes, predictions, Blizzard character names, famous quotes and unknown names; `show_script.check()` now also refuses a non-story line that names something the show's scenes don't. Samples: Kevin's project files `goldcandle-scripts-2026-12-22/`. Status: PR open, waits on Kevin's yes (it changes what public shows say). **Big bank (Kevin, Dec 22: "a massive bank ... or a script generator", "Build it"; "make sure the goblins make sense accurate, interesting to listen to and in the world of warcraft universe"):** `studio3d/line_bank.py` builds about 4,700 distinct lines from about 600 parts (hellos by the lead story's mood, Tuesday reset and holiday hellos, sign-offs, handoffs, replies, reactions, trade asides, guest tags), each part a whole sentence so any pairing reads right, every joined line through `vet()` and an echo filter (no word said twice). One voice per goblin: Grix the showman, Zip quick and excited ("boss"), Mags calm and practical, Fenwick dry and old ("young Grix"). Lore: only WoW: Forever places (before The Burning Crusade: the Steamwheedle towns Booty Bay, Gadgetzan, Ratchet and Everlook, the capitals, Dalaran, Hyjal), checked against warcraft.wiki.gg's Forever page; later-expansion places are refused. No repeats: `line_bank.walk()` orders lines so neighbours share no part; `show_script.Picker` walks that order, so a show kind repeats no line within 60 days, and the hello and sign-off (373+ lines) repeat across no show within 60 days (`test_line_bank.py`). Samples: `goldcandle-scripts-2026-12-22/5-a-week-of-shows.md`, `6-long-team-shows.md`, `7-line-bank-counts.md`. Done: merged Dec 22 (PR 279) after Kevin's yes.
- [x] **46. AI that writes new lines for free.** `studio3d/script_ai.py` asks a model for new lines for one bank and runs each through `vet()`; what is kept goes into a review file, never straight into a show. Nightly use was ruled out: the plan is made once on a GitHub runner, a model there is one more 3 AM failure, and GitHub's free model service closed on July 30, 2026. Choices for Kevin, all free: (a) paste brief C into Gemini or ChatGPT on the web and run `script_ai.py vet --file lines.txt --slot <bank>`, nothing to install; (b) Ollama with a small model (qwen2.5:3b fits the GTX 1060) on his PC, an install that needs his yes; (c) a Gemini free-tier key as a repository secret, a new credential that needs his yes (rule 4 of `AI_HANDOFF.md`). Suggested: (a) now, (b) later if he wants it hands-off. Status: tool built, provider waits on Kevin. Done: merged Dec 22 (PR 296) after Kevin's yes.
- [x] **47. Emotes on every line.** Each beat in the show plan now carries `emote` (cheer, laugh, shrug, point, rub, bow, flex, wave, salute, nod, clap, think: `show_lines.EMOTES`), from the line's bank or from its role and mood (raid prep from the raider's side). Story beats carry none: `gesture_plan.py` times those to the stressed word. Next: the anchors task makes an original move for each emote and plays it on the line's stressed word, at most one emote move per line and no move twice in a row. Who: anchors task (Claude). Status: done, merged Dec 22 (PR 279) after Kevin's yes.
- [x] **48. Lines that know more.** Ideas that need data the scenes don't carry yet: a profession aside for index cards (the index's biggest sector, already a verified figure), Darkmoon cards and other items with no kind (`about` empty), and Mags's tag naming the next raid night (needs a raid schedule source). Status: done, merged Dec 22 (PR 296) after Kevin's yes.
- [x] **49. Grow the bank with free AI.** `script_ai.py` proposes whole lines for the `show_lines.py` banks; next, let it propose new parts for `line_bank.py` (a greeting, a react remark, a trade action), so each kept part adds dozens of lines. Also: Fenwick and Zip say little in a short show (their reply is cut there), so give them a short-show line of their own when it fits the 35 s limit; and a Darkmoon card kind for card items. Who: Claude. Status: done, merged Dec 22 (PR 296) after Kevin's yes.
- [x] **50. News Shorts that say what changed (Claude, Dec 22).** Kevin: "it mentions there are mage buffs but doesnt say what are the actuall buffs, we need better summaries and explanation, while also reducing the amount of wasted air time". The Dec 21 Mage Short said "buffs are on the way" and the forum Short read 1 of Kaivax's 7 changes. Now every figure is read (grouped by class), a Wowhead story takes its changes from Blizzard's own post, a story with no post says so, and the news Short drops its toss, count echo and thanks line (`AI_HANDOFF.md`, Dec 22). Sample: branch `script-previews` (`report.md`). Done: merged Dec 22 (PR 290) after Kevin's yes. Dec 23: Kevin again ("the patch notes and updates episodes actually list the updates or notes, latest episode didnt state the patch notes"): the Dec 22 hotfix Shorts read one fixed line. Now a hotfix, crafting or gear story names what changed (from its headline) and reads Blizzard's own hotfix lines about it when the forum has them; a hotfix story that names no change, or patch notes from Wowhead, get no Short (PR 349, merged Dec 23). Dec 23 later, Kevin: "the rogue hotfix video still doesnt have details": now every change the Wowhead article lists is read (names and old and new values from the page), and a change story with no list makes no Short and raises the news alert (PR pending).

### Phase 10: visual polish (Kevin's Dec 22 notes)
Kevin, Dec 22: "what other visual work we can do on goldcandle to make this better and more polished?", then "Add and
make stills" for the list below. Labelled V1, V2 ... so they never clash with other numbers. Proposals: nothing here is
built until Kevin has seen a quick still. Found from the Dec 22 test show stills (`goldcandle-studio-2026-12-22`,
`goldcandle-anchors-2026-12-22`) and outside guides on safe zones and caption styles (sources at the end of this file).
Ranked by look change for the effort.

- [x] **V1. A clean top band.** The header packs logo, GOLD NEWS, LIVE FROM THE TRADING FLOOR, date, realm, the AI label and
  the data time in small Inter text; at phone size most of it can't be read, and at 5.1 s of the Dec 22 test show it sits on
  Grix's brow just above his glasses. App buttons cover about the top 15% (288 px) anyway. Keep the logo, ON AIR and a small
  AI label (YouTube's rules need it); show date and realm once, in the first lower third. A test fails if any header pixel
  overlaps the speaker's eyes (extend item 2's check to the header). Who: Claude. Size: S. Done: merged Dec 22 (PR 303) after Kevin's yes.
- [x] **V2. Colour grade and lens finish.** The picture is one muddy orange-brown and the goblins don't separate from the set;
  the screen wall behind close-ups is sharp and busy. In Blender's compositor (free): warmer skin, cooler shadows, soft bloom
  on lanterns and screens, a light vignette; shallow focus on close-ups and three-quarter singles so the screen wall softens
  (`show_stage.aim` already takes an f-stop; most show cameras pass none). Switch to turn it off, like `GOLDCANDLE_ANCHOR_FINISH`.
  Check the render time per frame. Who: Claude. Size: S to M. Done: merged Dec 22 (PR 303) after Kevin's yes.
- [x] **V3. A goblin graphics kit.** All overlays are flat Inter boxes in an app style, so the 3D goblin world and the graphics
  read as two shows. One kit for header, ticker, lower third and chart cards: brass, parchment and riveted-iron frames, a free
  (OFL) display font with character for headings (Inter stays for small figures), one in and out move for all (slide, small
  overshoot, settle). Original art only. Who: Claude; ChatGPT can mock frames (brief B). Size: L (M for header, ticker and
  lower third first). Status: Dec 22, built for the top strip, ticker, story strap and chart card frame (`media/goblin_kit.py`,
  font Cinzel under the OFL); `GOLDCANDLE_GRAPHICS_KIT=off` restores the old look. Done: merged Dec 22 (PR 300) after Kevin's yes.
- [x] **V4. Grix beside the charts.** Same as item 13 (waist-up beside the card, pointing at the part being said); listed here
  for the ranking only. Done: merged Dec 22 (PR 309) after Kevin's yes.
- [x] **V5. The figure lands.** Each story's big number stamps in on the spoken word: a scale punch, a small gold-coin spark and
  a short coin sound. It shows the published figure from its first frame (item 33), so nothing counts up. Who: Claude.
  Size: S to M. Status: done, merged Dec 22 (PR 298) after Kevin's yes.
- [x] **V6. Caption style.** One fixed band in the lower middle (above y 1390, clear of faces), 2 to 4 words at a time, item
  names and figures in gold, strong outline. Today the captions are plain white and move with the shot (on the desk in the
  room shot). Belongs with the captions work (PR 287). Who: Claude. Size: S. Status: built Dec 22 (branch
  claude/goldcandle-captions, waits for Kevin's yes): `broadcast_v2.caption_styled`, singles and the room in the upper band
  (404 to 580, above the eyes, so a cut between them keeps the words in place), chart and box shots in the lower band (1146 to
  1318, under the card), the spoken word on a pill, names and figures in gold. GOLDCANDLE_CAPTION_STYLE=classic goes back. Done: merged Dec 22 (PR 299) after Kevin's yes.
- [x] **V7. Set surfaces and close-up backgrounds.** Stone floor and desk wood read as flat cartoon tiles next to the detailed
  goblins (`painted_textures.py`), and in close-ups floor tiles show above the desk behind Grix. Bevels, roughness and dirt,
  a darker floor, and close-up cameras framed so the screen wall, not the floor, sits behind heads. Who: Claude. Size: M.
  Built Dec 22 (branch `claude/goldcandle-set-surfaces`): `studio3d/set_surfaces.py`, run once by `show_stage.py`. Floor:
  procedural flagstones (warped 2D Voronoi on the floor plane), grout groove and chipped bevel by bump, dirt in the cracks,
  grime patches, roughness 0.95 in the grout to worn smoother patches, about half the old albedo and nearly grey. Desk top
  only (`Desk counter` and its curved copy; goblin_decor's beams keep their wood): boards along the curved desk's arc with staggered joints,
  grain and figure, thin seams, varnish (smudged roughness, a light coat) and soft wear on the rounded edge. Close-ups:
  every seated anchor's CLOSE, THREEQ and TIGHT camera casts 16 rays past the head and shoulders; if any land on the floor
  the camera comes down in 10 cm steps (same aim, at most 60 cm, never within 20 cm of the counter top), and again after
  show_stage's own checks move one, only if that keeps the shot clean. No new lights, no displacement, no image textures.
  Switch: `GOLDCANDLE_SET_SURFACES=off` keeps today's painted floor, desk top and aims. Status: test render, waits for
  Kevin's look; touches item 16 (desk front) and item 46 (Zip's shots, not changed here). Done: merged Dec 22 (PR 297) after Kevin's yes.
- [x] **V8. Smoother goblin motion.** Same as item 15 (RIFE in-betweens), plus light motion blur on the goblins. Listed here
  for the ranking only. Status: see item 15. Done Dec 23 (PR 377).
- [x] **V9. One cover per show on YouTube too (Kevin, Dec 23).** Kevin: "why is YouTube the only one without different
  thumbnail for the different shows?" TikTok, Instagram and Facebook pick their cover at 0.5 s, which is the 1 s title
  card (item 21, Kevin's art for each show). YouTube now takes a custom thumbnail on our Shorts (the Dec 22 runs say
  "Thumbnail set"), and it got the Grix desk portrait, the same picture for every show. Now `show3d.py compose` saves
  frame 0 as `title-frame.jpg` and `media/thumbnail.py` sends that, so YouTube shows the same cover as the other apps.
  No extra air time (the title card was already there). Switch: repository variable `GOLDCANDLE_YT_THUMB=grix` brings
  the portrait back. Status: done, merged Dec 23 (PR 351) after Kevin's yes. Still open: Price Alert and Faction Gap have no card of
  their own (they fall back to the Grix portrait behind the words); the catch-up and tap-to-post paths set no custom
  picture (YouTube then picks a frame itself); thumbnails already on YouTube keep the old portrait.

### Phase 11: more WoW Forever (research, Dec 22)
Kevin, Dec 22: "How can we include more world of warcraft forever into goldcandle? analysis and research?" Labelled F1, F2 ...
so they never clash with other numbers. Research only: nothing here is built. Each item says what it is, why players would
care, a rough size (S, M, L as above) and whether it runs free. Ranked by what players gain for the effort. Sources at the
end of this phase; facts marked "reported" come from fan sites, not from Blizzard.

**What GoldCandle already covers of WoW Forever (checked in this repo, Dec 22).** Prices from Blizzard's API every hour for
all four regions (US, EU, KR, TW) and every launch ruleset (PvP, Normal, RP, RP-PvP; KR and TW have only PvP and Normal), each
with its Alliance, Horde and Blackwater neutral house (`collector/regions.ts`); Goblin Ledger indexes and the Cooldown Crafts
index (`docs/INDEXES.md`); 13 watchlists including Raid consumables, Camp & stations and Cooldown crafts; flips between a
faction house and the neutral house; profitable crafts; weekly resets per region; the addon's 2,512 Forever recipes; news
Shorts from Blizzard's forum and Wowhead (`media/news.py`, `media/wowhead.py`). Gaps found: the shows read US data only;
nothing follows Hardcore (`KNOWN_RULESETS` only reports a new ruleset); no event calendar; no before/after check on a
Blizzard change; no list of items new to the auction house; nothing on the Black Market Auction House or economy holds.

- [x] **F1. Hardcore from day one (Feb 4, 2027).** Blizzard opens Hardcore on February 4 at 3 PM PST as its own ruleset:
  permadeath, Legacy points don't carry in, and Self-Found characters can't use the auction house, trade or mail. Its
  market starts from nothing, which no other tool will have charted from hour one. Plan: confirm its houses on the API the
  day it opens (the collector already flags a new ruleset), add it to the app's picker, keep its own history and indexes,
  and a "Hardcore launch week" show (first prices, what doubled, what crashed). Blizzard doesn't say whether standard
  Hardcore has its own auction houses, so check before promising anything. Size: M. Free. Status: built Dec 22 (branch `claude/goldcandle-hardcore-day-one`, waits for Kevin's yes): the collector starts on Hardcore's own houses by itself the hour Blizzard lists them, as realm "hc", when each house's name gives one faction (`collector/regions.ts hardcoreHouses`; `GOLDLINE_HARDCORE=off` turns it off); its history and latest files follow from there. From Feb 4 to 11 the daily adds a HARDCORE WEEK card (`media/hardcore.py`): the busy Hardcore item that moved most from its first hour to now, 25% or more, Horde house first. No houses, no card. Left: the app's house picker (an app update), Hardcore indexes, and checking the real house names on Feb 4. Done: merged Dec 22 (PR 329), ready for Feb 4.
- [x] **F2. Did the change move the market?** When Blizzard posts a class, raid or recipe change (already read for the news
  Shorts), save the items it touches and, 24 hours and 7 days later, compare their prices with the week before. One app card
  per change and a short "after the patch" segment for Fenwick. Uses only our own price history, so every figure stays
  verified; it says what moved, never why. Size: M. Free. Status: the show part is built Dec 22 (branch `claude/goldcandle-after-the-patch`, waits for Kevin's yes): `media/after_patch.py`, an optional AFTER THE PATCH card in the daily that Fenwick reads, a day (20 to 30 h) and a week (6.5 to 7.5 days) after Blizzard's WoW Forever hotfixes, patch notes or class tuning: the sector index that moved most since the post's hour (3% or more) and the GoldCandle 100, from `index/113.json`. It compares indexes, not the items a post names (posts name spells more often than items). Left: the app card per change. Done: merged Dec 22 (PR 334).
- [x] **F3. Raid-night shopping by raid.** Raids opened Dec 9: Barrow Deeps (10), Hyjal Summit (20), Onyxia's Lair (40, needs
  the Drakefire Amulet; Blizzard advises fire resistance). Split the Raid consumables list into one basket per raid (fire
  resistance potions and gear for Onyxia, and so on), a "cheapest hour before reset" line in the app and addon, and Mags's
  raid show led by the basket of the week. Item lists need an in-game check. Size: S to M. Free. Done: merged Dec 23 (PR 367): a Raid night list in the app with a basket per raid priced now (Onyxia's adds Fire Protection Potion, Greater Fire Protection Potion and Flame Deflector, and lists 68 pieces of +10 fire resistance gear, from tooltips via `collector/build-raids.ts`) and the cheapest hour of the week before reset from the hourly history (one full raid week so far). Barrow Deeps and Hyjal use the plain Raid consumables list (Blizzard gives no raid-specific advice for them); every basket needs an in-game check. Mags's raid show is unchanged: it reads the daily recap, which has no per-raid figures yet (a collector change, left for Kevin's word).
- [x] **F4. Event calendar with prices.** Feast of Winter Veil runs Dec 15 to Jan 2 in Forever, with new holiday patterns
  and recipes and holiday reagents from vendors. Add an event strip in the app (dates from Blizzard's own posts only), an
  "event basket" of the items each event touches, and a before/during/after comparison when it ends. Later events are added
  only once Blizzard announces their dates. Size: M. Free. Done: merged Dec 23 (PR 373): `src/data/events.json` (Winter Veil Dec 15 to Jan 2 from Blizzard's news 24315750), an event strip on the app's Overview, the event basket and a before/during/after comparison with a week-after-vs-during figure (`src/lib/events.ts`). The app shows it from its next release.
- [x] **F5. New on the auction house.** Forever adds over 600 recipes and hundreds of new drops, and the spring 2027 update
  brings two dungeons, two raids and a legendary questline (Blizzard roadmap, reported; no names yet). A daily list of items
  seen on the auction house for the first time, with their first price and how fast it settles, in the app, the addon and
  the daily show ("new this week"). When the spring patch lands, this is the first place its new items show. Size: M. Free. Status: built Dec 22 for the daily (branch `claude/goldcandle-new-on-ah`, waits for Kevin's yes): the collector writes `new/<house>.json` every hour (items first seen on the house in the last 7 days and listed in the last day, with first hour and first price; `collector/store.ts newRow`, published to R2 with `latest/`), and the daily adds an optional NEW THIS WEEK card with the busiest of them on house 113 (`media/new_items.py`). Left: the app and addon lists. Done: merged Dec 22 (PR 333).
- [x] **F6. Europe in the shows.** EU, KR and TW prices are already collected but every show reads the US. Start with one EU
  card in the daily (the biggest EU move), then an EU daily if the results log shows it is watched. A full EU show is about
  35 more render minutes on GitHub's free runners (item 25). Size: S for the card, M for a show. Free. Status: the card is built Dec 22 (branch `claude/goldcandle-europe-card`, waits for Kevin's yes): `media/europe.py`, an optional EUROPE card in the daily with the busy item that moved most in 24 hours on the EU PvP Horde house (20% or more, the 7-day average agrees, checked against the EU history, which reaches R2 every 3 hours). An EU daily waits for the results log. Done for the card: merged Dec 22 (PR 331). A full EU show is still open (item 25).
- [x] **F7. Campfire and Blueprint market.** Blizzard's campfire objects (Sharpening Wheel, Faction Banner, Incense Candle,
  Tanning Rack and others) unlock at skill 20, and advanced ones come from Blueprints that dungeon bosses drop. Add a Camp
  index next to Cooldown Crafts, and show Blueprint prices when they are listed. Whether Blueprints can be sold is not
  confirmed, so check in game first. Size: S. Free. Done: merged Dec 23 (PR 364): a Camp list in the app next to Cooldowns (cost, sale after the house cut, profit per craft, Blueprint price) from 39 camp objects and 26 Blueprints found in the game's own tooltips (`collector/build-camp.ts`); Blueprints sell (all 26 listed on every US house on Dec 23); Camp & stations watchlist v4 adds the 31 missing items; method in `docs/INDEXES.md`. The app shows it from its next release.
- [x] **F8. Safer mail in the addon.** Blizzard can put a "Temporary Economy Hold" on accounts that receive gold it suspects
  was bought (no trade, mail, guild bank or auction house, usually 72 hours), and players on the forums worry about being
  sent gold on purpose. The addon's Open all could pause on gold from a character that isn't yours, a guildmate or a known
  buyer, and ask first. It never blocks; it asks. Size: S. Free. Status: built Dec 26 in Guilded PR 1971 (Open all asks before it
  takes gold from someone you don't know), not merged and not seen in game yet; waits for Kevin's yes. Done: merged Dec 26 (Guilded PR 1971) and public in the addon's 0.8.0 beta, with a switch in Settings.
- [x] **F9. Legacy talents and supply.** Bountiful Harvest gives gatherers more herbs, ore and leather; Reagent Economy removes
  reagent costs from class spells. A research note and one show segment on what our data shows for gathered materials and
  vendor reagents since launch, with no cause claimed. Size: S. Free. Done: merged Dec 23 (PR 374): note `docs/LEGACY_SUPPLY.md` (Blizzard's own words on both talents; Nov 18 to Dec 23 on the US PvP Horde house: herbs -24.8%, ores and bars +1.0%, leather -53.6%; reagents mixed and thin) and an optional GATHERED MATS card in the daily when herbs, ore and leather all moved the same way by 5% or more in seven days (`media/gathering.py`, about 6 of 29 days). No cause claimed. Switch `GOLDCANDLE_GATHERING=off`.
- [x] **F10. Weekly Forever economy report page.** A rival site already posts daily and weekly Forever reports for Europe and
  the Americas. GoldCandle has the data for all four regions and the weekly recap file: one public web page per week (and the
  podcast, item 28, can read from it). Size: M. Free (R2 or kcaron.top). Done: merged Dec 23 (PR 365, `collector/weekly-report.ts`, `.github/workflows/goldcandle-weekly-page.yml`, Thursdays 09:17 and 21:17 UTC). Public since Dec 23 on Kevin's "Make it public" (switch file `GOLDCANDLE_WEEKLY_PAGE`, PR 380): https://data.kcaron.top/reports/weekly/2026-12-22.html (US and EU; Korea and Taiwan fill in on the Thursday run). Left: a link from kcaron.top, and the podcast reading `reports/weekly/<key>.json`.
- [x] *Dropped (Kevin, January 1, 2027).* **F11. Black Market Auction House watch.** The BMAH sits at Powderfuse Port in the Riverglades and sells Dungeon Set 1
  gear, pets and tabards. Blizzard's API doesn't list it as far as we know, so it would need players' addons to record what
  they see and share it through Guilded. Size: L. Free, but depends on players opting in. Not buildable from here (Dec 23): Blizzard's API doesn't list the Black Market Auction House, so it needs players' addons to record and share what they see (the addon lives in the Guilded repo), and players opting in. Size L; waits for Kevin to want the addon side.
- [x] **F12. Transmog collectors.** Forever adds a transmogrifier, appearances from dungeon drops for the whole group, and some
  rare cosmetic-only items. A Transmog watchlist of bind-on-equip items whose price sits well above their stats' value, once
  we can tell which those are. Size: M. Free. Checked Dec 23: tooltips mark bind-on-equip on 4,539 of 6,029 gear items, but nothing in the repo turns stats into gold, so "well above its stats' value" can't be computed yet. Needs a reference first (for example the median price of the same slot, armour type and item level), and random-suffix gear shares one item ID, which mixes prices. Status: built Dec 26, branch
  merged Dec 26 (PR 457, Kevin: "Merge all six"); players see it since Dec 31, 2026 (app 1.9.0): the reference is gear just as good (same slot and type, stats, armor and damage
  within 5%, about the same level), and `collector/build-transmog.ts` writes the 57 pieces that cost four times that or more and sell
  every day to `src/data/transmog.ts`, the app's new "Collector looks" list. Items with random suffixes, special effects or weapon
  skill are left out. The list never says why a piece is dear: the look is our reading of it. Later: [ ] run it again now and then
  (prices move), [ ] a show card on it.

- [x] *Dropped (Kevin, January 1, 2027).* **F13. A backup source for Blizzard's hotfix notes (later option; Kevin, Dec 23: "Hold off").** Kevin asked for a third
  news source. Checked Dec 23: Blizzard's own news page ("WoW: Forever Hotfixes", worldofwarcraft.blizzard.com/en-us/news/24315281)
  carries the same notes as the forum hotfix thread (newest Dec 18 then), PatchBot copies the forum about 5 minutes later
  with no free feed, the EU forum mirrors the US thread, and Warcraft Tavern and Icy Veins report like Wowhead. None had the
  Dec 22 Arcanum of Rapidity or Dragonbreath Chili changes. So the news page would only help when the forum can't be read:
  read it as a fallback in `media/news.py` when the forum's JSON fails. Size: S. Free. Status: on hold, Kevin's word.

- [x] **F14. News Shorts say every change, for every kind of alert (Kevin, Dec 23: "make sure this works for every alert and
  wont break in the future").** Done Dec 23. Every Wowhead story's own article is read (`wowhead.article_changes`): item and
  spell together, the article's lists kept apart ("Four items", "Eight more effects"), old values said, tooltip effects in
  plain words, one card per list with a row per change. Tests from real articles of each kind (class, raid, hotfix, craft,
  policy, other) and real Blizzard posts (hotfixes, class tuning, PTR notes, a letter) in `media/fixtures`, run by
  goldcandle-checks on every change. `show_script.check` stops a news Short that would drop a listed change (render alert),
  and `produce.py` names `wowhead-changes` (a change story with no readable list) and `wowhead-layout` (an article page with
  no post text) in the news source alert. Open: a Blizzard hotfix post with more than six changes says six and the card
  gives the full count; a Short can't fit 26. (Jan 1, 2027: a list of five or more was refused by the show's own check; fixed with item 23, PR 500.)

- [x] **F15. Nothing gets stuck, frozen or stopped (Kevin, Dec 23: "reserach how autopmatic video piplines operate and try to
  improve oour pipline").** Done Dec 23, after reading how unattended pipelines are kept running (watchdogs, time limits,
  resume from the last finished step, deadline checks, an alert when work keeps being skipped). Already in place: retries,
  resume from finished render parts, one show at a time soonest deadline first, post-once records, news that fails loudly.
  Added: (1) the missed-show check watches the last days too, not only today, and starts a still-missing show again once a
  day (`render_watch.due_shows`, LOOKBACK_D); (2) a scheduled show skipped two hours past its normal start alerts with the
  reason produce.py gave (`show_pick.skip_alert`; the Dec 22 weekly's "not reset day" loop); (3) every job of the posting
  pipelines has a time limit, so a frozen machine can't hold the one-at-a-time queue for GitHub's default six hours;
  (4) each automatic pipeline's health (ok, late, stuck) is in goldcandle-status.json for the dashboard and alerts once
  while late or stuck (`render_watch.py pipelines`). Open: the dashboard panel that shows `pipelines` (dashboard repo);
  a free outside check-in service (healthchecks.io) as a third clock if both GitHub's schedule and the collector stop.

- [x] **F16. Use GitHub Pro's extra machines (Kevin upgraded Dec 23: "videos keep failing").** Pro runs 40 jobs at once
  across Kevin's repos (free: 20; a 30-job test ran 34 together on Dec 23). Actions minutes stay free (public repository),
  artifact storage goes from 500 MB to 1 GB. A posting show now renders on 30 machines (29 with the PC on), its redo pass
  on 30, PC fallback parts on 12, leaving 10 for posting, alerts, watchdogs and other repos (`render_budget.GITHUB_SLOTS`,
  `render_split.estimate` lanes). A 62-part show takes two rounds of machines instead of four.

- [x] **F17. Scheduled shows can't be starved, and posting shows don't wait on the PC (Dec 23).** The Dec 22 weekly sat 18
  hours: it lost the queue to raid prep, then to two news Shorts (urgent news counted as due "now", the weekly only by
  midnight), then its own day ended. Now a daily, weekly or raid prep counts as due two hours after its normal start at the
  latest and then goes before any news Short (`show_pick.latest_start`), the soonest deadline first among late shows. Posting shows render on GitHub only (30 machines on Pro):
  the Dec 22 Dragonbreath Short took 6.5 hours when the PC stopped part-way. The file GOLDCANDLE_SHOW_USE_PC brings the PC back.
- [x] **F18. Two lines: scheduled shows in one, price alerts and news in the other (Dec 23, from Kevin's ask to run the late
  weekly beside the daily).** Merged Dec 26 (PR 452, Kevin: "Merge all six"). A show takes about 85 minutes, only 36 of them on many
  machines, and everything else due waited for all of it. Now each line has its own queue (`media/show_queue_lines.py`,
  `show_pick.py --line`, one show at a time in each) and picks only its own kinds, so both can never make the same show. A news
  Short that starts while a scheduled show is still rendering takes the 10 machines left over, so the scheduled show is never
  slowed; otherwise each gets 30. Resuming, restarts, the four-tries limit and the health check look at each line by itself.
  The collector's signal starts the scheduled line and `goldcandle-news-start.yml` passes it on to the news line. Repository
  variable `GOLDCANDLE_TWO_LINES=off` goes back to one line. Check after the merge: a collector signal starts one run in each
  line, and the first evening with a daily and a news Short together. Who: Claude. Size: M. Free.

- [x] **F19. Instagram never skipped (Kevin, Dec 23: "fix the instagram").** The Dec 22 daily, held for its release time,
  went out on YouTube, TikTok and Facebook from the catch-up job at 17:19 UTC; Instagram was paced (two windows a day, six
  hours after the last Reel), and with every new show posting its Reel at once the six hours never passed, so missed videos
  waited for days. Now a show's first release takes Instagram with it, missed videos go newest first three hours after the
  last Reel in four windows a day, and the catch-up report names every video still waiting (`media/catch_up.py`).

- [x] **F20. Week in Gold up for the Tuesday maintenance, Semaine en Or at noon (Kevin, Dec 24: "make weekly finish earlier on Tuesdays instead?
  in best world we get them during patch server downtime").** The US servers go down Tuesday at 10 AM Toronto for an hour
  (noon on Dec 8). A weekly renders in 1 h 20 to 2 h 50. Week in Gold goes public at 9:50 AM, Semaine en Or at noon (Kevin, Dec 24:
  "semaine en or fix so it airs at an optimal time tuesday noonish"). Kevin, Dec 24: "Start weeklies later" (they had started at 12:30 AM
  and would have waited 5 to 8 hours): from the week of Dec 29 they start at 6:35 and 8:35 AM Toronto, about three hours before
  their times, from the 7 days to 6 AM (`collector/weekly-early.ts`, `media/weekly_early.py`, `release.WEEKLY_*`), summer and winter.
  That covers the slowest render, or a usual one that fails and is made again; the usual wait is under two hours. A late one goes
  public when it is finished and is still made up to 72 hours after its week ends, once ("make sure shows are not skipped even
  if they dont start on time"); the render watch starts either one again 20 minutes after its time. Podcasts, the app and the economy page keep
  the full reset-to-reset week, so their figures can differ a little from the shows'. Left: check on Dec 29 that
  they were up by 10 AM and 12:05 PM with the same figures, then tick this. The owner dashboard lists one time for the weekly (the
  English one); a row for the French one needs a small change there. Later idea, not asked: in a week with a big patch, open on what the patch does. Done: both came out on time on Dec 29. The dashboard row for the French one is built (Jan 1, drafts here and in owner-dashboard, wait for Kevin's yes).

- [x] **F21. Daily, raid prep and faction show in the evening, with fresh prices (Kevin, Dec 24: "review our schedule for every show",
  then "move all three but make sure information doesnt start stalle to long if a show stayts a couple hours without posting after
  rendering prices because useless").** From Dec 25 (`media/live_day.py`, Toronto times): raid prep starts Tuesday and Friday 2:35 PM
  (public about 4 to 5 PM), the faction show Sunday 3:35 PM (about 5 to 6 PM), the daily 5:35 PM (about 7 to 8 PM). Each reads the
  newest prices when it starts and posts the moment it is finished, never held, so its prices are about 2 to 3 hours old when it is up.
  The daily and raid prep tell their own 24 hours up to that snapshot (`collector/live-day.ts`), so their figures differ from the
  app's and Discord's 7 AM recap. A stopped show is picked up only within 2 hours; later it starts over with new prices.
  Why evening: gold traded per hour on US PvP Horde peaks around 7 PM (hourly sales, 17 days, Nov 20 to Dec 23). Next: compare
  views with the two weeks before, around Jan 8. Who: Claude. Size: M. Free.
- [x] **F22. No evening show is skipped for starting late (Kevin, Dec 24: "make sure shows are not skipped even if they dont start on
  time").** A daily, raid prep or faction show that missed its start stays due, past midnight too, until the next of its kind may start
  (`media/live_day.py` is_open), and reads the prices of the moment it starts. One per show per day (its key stays its own day); its date
  is its prices' day, like "Prices as of". Order: today's shows, then ones left from earlier, then alerts and news; the Tuesday weekly
  first (`studio3d/show_pick.py` turn). A raid prep up at raid time or later doesn't say "tonight". One that can't be made (no fresh
  prices, no story) opens an alert issue two hours after its start and is tried on every check until the next one takes its place.

**Suggested order:** F1 first, because February 4 is a fixed date and the first hours can't be collected later; then F2 and
F3, which reuse what the news and raid shows already read; then F4 and F5. Nothing public changes until Kevin has seen a
sample.

**Sources (Phase 11, read Dec 22 unless noted):**
- Blizzard, Hardcore rules and date: https://worldofwarcraft.blizzard.com/en-us/news/24319210
- Blizzard, Deep Dive panel recap (campfires, Blueprints, 600 recipes, Legacy, rulesets, transmog), via Wowhead's blue tracker: https://www.wowhead.com/forever/blue-tracker/news/eu/24303313
- Blizzard, Forever overview (setting, level 60, Skyborne, launch Nov 4): https://worldofwarcraft.blizzard.com/en-us/news/24302093
- Blizzard, raids and resets (already in `docs/WOW_FOREVER_CONTEXT.md`): https://news.blizzard.com/en-us/article/24320506
- Blizzard support, Temporary Economy Hold (as summarised by timesaver.gg; the support page itself was not opened): https://us.support.blizzard.com/en/help/article/386826
- Wowhead, realmless rulesets: https://www.wowhead.com/forever/news/no-more-realms-in-wow-forever-382866
- Wowhead, Black Market Auction House: https://www.wowhead.com/forever/news/buy-gear-pets-mounts-and-more-on-the-wow-forever-black-market-auction-house-383078
- Warcraft Tavern, Winter Veil in Forever (Dec 15 to Jan 2): https://www.warcrafttavern.com/forever/news/the-feast-of-winter-veil-holiday-event-has-begun-in-wow-forever/
- Spring and summer 2027 roadmap, reported from Blizzard's BlizzCon graphic: https://www.hardcorehelper.com/forever/guides/wow-forever-raids-roadmap
- Rival economy reports: https://classicwowforever.com/economy/
- Player views on TSM and the auction house (Blizzard forum, Oct 12): https://us.forums.blizzard.com/en/wow/t/tradeskillmaster-has-become-unhealthy-for-wow%E2%80%99s-economy-%E2%80%94-should-it-still-be-allowed/2379645
- Players' addon list and mail worries (Blizzard EU forum): https://eu.forums.blizzard.com/en/wow/t/which-addons-and-tools-are-you-using-for-forever-i-made-a-list/637535?page=2

### Phase 12: more WoW flavor (Kevin, Dec 22)
Kevin, Dec 22: "How do we incorporate more wow elements or references in this project?" Phase 11 covers data features;
this phase is words, names, set and sound. Labelled W1, W2 ... so they never clash with other numbers. Ranked by value
for effort. Proposals: nothing is built until Kevin has seen the sample. Samples: Kevin's project files
`goldcandle-wow-flavor-2026-12-22/`. Lore stays before The Burning Crusade: Bilgewater, Kezan, Undermine and Gallywix
are later and stay refused by `show_lines.vet()`; the goblin world is the Steamwheedle Cartel's towns.

- [x] **W1. Winter Veil, not Christmas.** `line_bank.HOLIDAY` greets with real-world Christmas. While the in-game Feast of
  Winter Veil runs (reported Dec 15 to Jan 2 for Forever; check a Blizzard source and add it to
  `docs/WOW_FOREVER_CONTEXT.md` first), use Winter Veil hellos, sign-offs and a Fenwick reply. Needs "Winter", "Veil",
  "Feast" in `show_lines.LORE`. Later holidays only on Blizzard-posted dates. Size: S.
  Built Dec 22 in PR 323: `line_bank.EVENTS` (Dec 15 to Jan 2), 15 hellos and 9 sign-offs, Dec 24 and 25 greet with Winter Veil; order is holiday, Tuesday reset, event, mood. Status: done, merged Dec 22 (PR 323) after Kevin's yes.
- [x] **W2. In-world segment names.** The Gadgetzan Wire (alerts, Zip), Fenwick's Ledger (market index), Guild Bank Hour
  (raid desk), Across the Counter (faction gap), Dockside Flip (flip of the day), The Workbench (top craft). On the strap,
  in Grix's toss (`TOSS_LEAD`/`SEGMENT_TOSS`) and as the podcast's segment names. Size: S.
  Built Dec 22 in PR 323 for the straps and Grix's tosses (BREAKING + ZIP • GADGETZAN WIRE, GUILD BANK HOUR + MAGS • RAID DESK, ACROSS THE COUNTER; Fenwick's Ledger was already there). The Dockside Flip strap merged Dec 22 (PR 332); the podcast's segment names are still open. Status: done, merged Dec 22 (PR 323) after Kevin's yes. The Dockside Flip strap and the podcast's segment names are left.
- [x] **W3. Mags names the raids.** Allow the phrases Barrow Deeps, Hyjal Summit and Onyxia's Lair, and Drakefire Amulet,
  in `vet()` (the dragon's name alone stays refused), and give the raid desk parts that use them with the reviewed facts
  (attunement, fire resistance). Size: S.
  Built Dec 22 in PR 323: tosses, replies and Mags's tags. Status: done, merged Dec 22 (PR 323) after Kevin's yes.
- [x] **W4. Neutral goblins.** A running bit for the faction gap: Steamwheedle trades with both sides. Parts for Grix's
  react and Zip's reply. Size: S.
  Built Dec 22 in PR 323: Grix's reacts, tosses and Zip's replies. Status: done, merged Dec 22 (PR 323) after Kevin's yes.
- [x] **W5. Podcast by ear.** A harbour bed (waves, gulls, creaking dock) under the cold open only, one padded ship's bell
  per segment change and a lower bell for the sign-off, from `goblin_audio.py`'s own sounds. Size: S. Done: merged Dec 23 (PR 366): `goblin_audio` waves, gull, creak, harbour and ship_bell; 2.2 s of harbour alone before the cold open, then about 20 dB under it; one bell per later segment, a lower bell for the sign-off; loudness still -16 LUFS. Switch `GOLDCANDLE_PODCAST_EAR=off`. Sample: Kevin's project files `goldcandle-roadmap-2026-12-23/podcast/w5-sample.mp3` (and `-before`).
- [x] *Dropped (Kevin, January 1, 2027).* **W6. Zeppelin past the window.** An original low-poly goblin zeppelin crossing the harbour window behind Mags now and
  then. Stills first. Size: M. Checked Dec 26 on two real stage scenes (price alert, raid prep): not worth building for the vertical
  shows. The title strip hides the top fifth of the frame, which leaves a 7% tall band of the back window, behind the lamps and
  pipes, in the two wide shots only (3 to 4 s a show); the side window behind Mags is an 8% sliver at the edge of his close-up.
  Come back to it if a horizontal show gets the 3D room, or if a camera is framed on the window.
- [x] *Dropped (Kevin, January 1, 2027).* **W7. Shark-jaw arch.** An original giant shark jaw around the vault door, a Booty Bay nod. Stills first. Size: M. The room has had
  no vault door since the Dec 23 set (P12), and the back window's arch, the next place for it, is under the title strip (see W6).
- [x] **W8. A sound tag per desk.** Steam whistle for the Wire, a far zeppelin horn for Across the Counter, a cash ratchet
  for the Dockside Flip. Original synths, under 1 s. Size: S. Status: built Dec 22 (branch `claude/goldcandle-desk-sound-tags`, waits for Kevin's yes): `goblin_audio.whistle`, `zeppelin_horn` and `till` (each under 1 s), played once as the BREAKING, ACROSS THE COUNTER and DOCKSIDE FLIP straps come up (`show3d.beat_sounds`); Mags's flip segment now carries the DOCKSIDE FLIP strap (W2's leftover). `GOLDCANDLE_DESK_TAGS=off` leaves the tags out. Sample: `goldcandle-roadmap-2026-12-22/w8-desk-sound-tags.wav`. Done: merged Dec 22 (PR 332).
- [ ] **W9. Sunday fishing.** If Forever keeps Booty Bay's Sunday fishing contest (check in game), a Sunday fish and cooking
  line or card. Size: M. Checked Dec 23: no Blizzard page confirms that Forever keeps the Sunday Stranglethorn fishing contest (Blizzard's support article 44811 covers modern WoW and Classic only; fan sites say Sundays 2 PM without a Blizzard source). Needs an in-game look on a Sunday (or a Blizzard post) before anything is built.
- [x] **W10. Hardcore Day One.** A special name and hello lines for F1's launch week. Size: S. Status: built Dec 22 (branch `claude/goldcandle-hardcore-week-lines`, waits for Kevin's yes): "Hardcore week" hellos (15) and sign-offs (9) for the Feb 5 to 11, 2027 shows (`line_bank.EVENTS` takes a one-time span with its year), no market claims; "Hardcore" allowed in `show_lines.LORE`. Done: merged Dec 22 (PR 330).
- [ ] **W11. Darkmoon Faire week.** Hello and card-collector segment, only on Blizzard-posted dates (with F4). Size: S. Built Dec 23 in PR 373 (merged), not airing: 15 hellos, 9 sign-offs and a DARKMOON CARDS daily card (`media/darkmoon.py`) that run only on Blizzard-sourced Faire dates in `src/data/events.json`. Blizzard has posted no Forever Faire dates (fan sites report Nov 9 and Dec 7, uncited); add the dated span with its Blizzard link when one is posted. Switch `GOLDCANDLE_DARKMOON=off`.
- [x] **W12. Podcast item of the week.** One item told with its own tooltip facts from `item_info.py`, no drop-zone claims.
  Size: S. Done: merged Dec 23 (PR 368): Fenwick reads the busiest riser or faller of the week with up to three lines of its own tooltip (`tip/`), its kind and vendor price; lines that fail `podcast.tooltip_ok` (show_lines refusals plus drop, zone and vendor words) are dropped, no lines means no segment. Switch `GOLDCANDLE_PODCAST_ITEM=off`. Check the first real episode's script.txt.

### Phase 14: new formats (Kevin, Dec 23)
Kevin, Dec 23: "Should we add shows for the other auction houses or a french show ... should we use AI to generate script or
ideas to make this polished and professional? (free ai)", then "Start both" (French weekly and the AI pass) and "Build both"
(playlists and a long weekly). Labelled N1, N2 ... so they never clash with other numbers.

- [x] **N1. French weekly recap, "Semaine en Or".** The same verified week as Week in Gold, in standard French: French
  script and gated French line bank (`studio3d/show_fr.py`), Kokoro French voices, French captions and screen words,
  Blizzard's French item names, g/s/c kept. One render a week, only 2:00 to 8:30 UTC after the English weekly is made and
  when nothing else is due; public at 7 AM Toronto. YouTube only, into the French playlist; no new social accounts.
  Switch file `GOLDCANDLE_FRENCH_WEEKLY` (off). Who: Claude. Size: L. Status: built and merged Dec 23 (PR 390), off.
  Kevin, Dec 23: "we continue working on french weekly tomorrow, change the voices and names" (he loves the podcast). Left,
  when Kevin picks it up: new French voices and new place names (he steers), a Blender look at the hook, index chart and
  sign-off, his OK of the first episode, then the switch file on main. Samples: `goldcandle-roadmap-2026-12-23/french-weekly/`.
  Dec 23 evening (Kevin: "lets start tommroows work for the french show"), branch `claude/goldcandle-french-voices`, not
  merged. Kevin, Dec 23: "for the names we keep the same english names" (Grix stays Grix in French). Voices, four rounds
  (`media/voice_options_fr.py`, `media/quebec_refs.py`, `media/goblin_fr.py`; clips on the voice-previews branch): VoiceDesign
  goblins (liked, but "a french france accent"), then clones of CC0 Common Voice Quebec volunteers ("alot better but they dont
  fit a goblin"), then those Quebec clones in the goblin voice colours with OpenVoice V2 (MIT). Kevin's pick, Dec 23: "4, dock
  boss" (G), saved as `media/assets/voices/fr/grix.mp3`; Qwen3-TTS Base clones it for every French line. Also on the branch:
  French lip sync with Rhubarb's phonetic recogniser, the card's price stamp and the description's in French ("Prix à 10 h 00
  HE"), and kind `weekly-fr` for hand-started samples. Private sample (run 403, 16 s): words about 90 percent clear; "hausse"
  can sound like "house" and "Saphir" blurs. Merged Dec 23 (PR 413) on Kevin's "Merge the voice". Dec 24 overnight (Kevin:
  "Make the full episode"), branch `claude/goldcandle-french-full-episode`, not merged: the voice reads "ôsse" for "hausse"
  and "Saphire" for "Saphir" (`voices.SAY_FR`, picked by `media/fr_say_test.py`; captions keep the real words), and the
  studio's wall screen shows the French realm line and axis words. First full private episode: run 409, 28.7 s, 1080x1920.
  French recogniser: "hausse" now right both times; still blurred: "Saphir" in the hook ("sa fière"), "Gentepression" in the
  goblin line; "gobelins" heard as "goblins". The wall screen showed "US • PVP HORDE" in run 409 (fixed on the branch, not yet
  seen in a render). Left: [ ] merge on Kevin's yes, [ ] "Saphir" in the hook and "Gentepression" (more spoken spellings, or
  drop that goblin line), [ ] his OK of the first episode, then the switch file on main. Later ideas: [ ] a French look for the host's model (a different jacket or hat), [x]
  the in-game event card (N6) in French (Dec 26, see N6). Samples: `goldcandle-french-weekly/`. Done: on since Dec 24 on Kevin's yes, YouTube only; the first public episode came out on time on Dec 29. The French look for the host is only an idea.
- [x] *Dropped (Kevin, January 1, 2027).* **N2. Free AI wording pass.** `studio3d/script_polish.py` rewords each English show's lines once at plan time, before
  voicing, with a free open model on the plan runner (llama.cpp and Qwen2.5-1.5B-Instruct, Apache-2.0; GitHub Models closed
  July 30, 2026). Hard gate per line: figures unchanged and in order, names kept and none added, up/down and fact words kept,
  `vet()` rules, at most 10 percent longer, the show no longer, `show_script.check()`. A line that fails keeps its original;
  any error or timeout means the original script. Sign-off, verdicts and Blizzard news are never sent. Log: `polish.json` and
  the job summary. Switch: repository variable `GOLDCANDLE_AI_POLISH=on` (default off). Who: Claude. Size: M. Status: merged
  Dec 23 (PR 387), off. Next: one run of `goldcandle-ai-polish-preview.yml` (private, posts nothing) to check speed, memory
  and wording; then Kevin decides whether to turn it on. Sample with a stand-in model: `goldcandle-roadmap-2026-12-23/ai-polish/`. Dec 23 real-model preview (Kevin: "test the ai wording pass"): Qwen2.5-1.5B changed almost nothing (about 15 s a short show, 2 GB); Qwen2.5-7B (about 45 s a short show, up to 100 s a long one, 8 GB) kept 1 or 2 small rewordings a show and the gate refused most of its tries; two kept lines only cut words, so the gate is stricter (PR 401). Recommendation: leave it off; worth another look with a better free model. Kevin, Dec 23: "we leave ai off". Parked: off in all shows (`GOLDCANDLE_AI_POLISH` unset) until a better free model is worth another preview.
- [x] **N3. YouTube playlists per show.** Gold News (daily, Price Alert and Faction Gap), Week in Gold, Raid Prep, Blizzard
  News and Semaine en Or. New videos join their playlist after upload (`media/playlists.py`, `publish.py`; never fails a post;
  `GOLDCANDLE_YT_PLAYLISTS=off` turns it off). One-time setup: workflow "GoldCandle YouTube playlists setup", dry run then
  apply, creates the five public playlists, sorts the videos already posted and saves the ids as the goldcandle-publish
  variable `GOLDCANDLE_YT_PLAYLISTS`. The YouTube sign-in already has youtube.force-ssl (Dec 23). Who: Claude. Size: M.
  Status: PR 393. Done Dec 23: merged (PR 393); setup run 51413804916 created the five public playlists and sorted 19 videos (one Dec 18 video unsorted); ids saved, new videos join by themselves.
- [ ] **N3b. Playlists on the other platforms.** Kevin, Dec 24: "can we group videos or create playlist or organise our
  videos on the other platforms also like youtube". Checked Dec 24. Size: S each. Who: Claude, unless marked.
  - Facebook: done by hand Dec 24 in Meta Business Suite (Content > Playlists, on the GoldCandle Page): the same four English
    names as YouTube, all 13 reels sorted (Gold News 5, Blizzard News 6, Week in Gold 1, Raid Prep 1). A reel can be in one
    playlist only. New reels do NOT join by themselves: Buffer's API has no playlist field and Meta's Graph API only reads
    `video_lists`. Left: sort new reels in Business Suite now and then (in Kevin's Chrome, no game open).
  - TikTok: playlists are not open to every account (TikTok's help page); grix.goldcandle had 0 followers on Dec 24, and
    guides say about 10,000 are needed. Check: TikTok Studio > More tools > Playlist. Buffer can't fill one either.
  - Instagram: linked reels ended Oct 28, 2026; "Series" is a Meta test for accounts Meta picks, in the app only, with no API
    (creator blogs, not a Meta help page). Check: profile > + > Series.
  - Look again at TikTok and Instagram around March 2027, or when either account grows.
  - Podcasts: linking a podcast feed in YouTube Studio makes its own podcast playlist, so the English and the French podcast
    each get one then (`media/PODCAST_SETUP.md`); nothing to add to `media/playlists.py`.
- [x] **N9. The app on the end card (Kevin, Dec 24: "Should the signoff also include quick gpldcandle application promotion or
  just a wcreen so it doesnt take air time?", then "Build it").** On screen only: the sign-off card keeps its big SUBSCRIBE
  button and, under it, shows the app's icon with "GoldCandle / Free app on Google Play" (French: "Appli gratuite sur Google
  Play") at 40 px, in place of the 24 px "link in the description" line. The two pitch lines went: Grix says them and the
  captions show them. Same box, same seconds, same spoken line, every live show, English and French
  (`show3d.subscribe_card`). Google Play is named in plain words; its badge and logo are not drawn. The podcasts say the app
  once, at the end: `podcast.CTA` already does, and the French podcast's own `CTA` too. The 2D long weekly's end card already
  names it. Who: Claude. Size: S. Status: done, merged Dec 24 (PR 426) after Kevin's yes. Pictures: `goldcandle-end-card-2026-12-24/`.
- [x] **N4. Long weekly on YouTube.** The weekly recap as an 8-minute 1920x1080 video drawn in 2D over the week's podcast
  episode (no 3D render, about 12 to 22 minutes of one GitHub machine a week, outside the show queue): the speaker's framed
  portrait and the crew, the weekly Short's own verified cards or cards built only from the spoken words, captions, W2
  segment names, chapters, the title-card thumbnail and an end card with that week's Short (`media/long_weekly.py`; workflow
  `goldcandle-long-weekly.yml` after the Tuesday podcast run). The 3D weekly Short stays the Short (TikTok, Instagram,
  Facebook, Shorts). Posting: YouTube only, once the switch file `GOLDCANDLE_LONG_WEEKLY` is on main (off). Who: Claude;
  Kevin watches the first one and says yes. Size: M. Status: PR 394. Samples: `goldcandle-roadmap-2026-12-23/long-weekly/`. Merged Dec 23 (PR 394), off until Kevin watches the first one. Jan 1, 2027: it had never run, not even after the Dec 29 episode (a run
  started with GitHub's own token doesn't wake another one), so there was no first one to watch. Now the podcast run starts it by
  name; the Dec 29 video was drawn by hand for Kevin: `goldcandle-long-weekly-2027-01-01/` in his project files. Switched on Jan 1
  (Kevin: "merge all 4", item 3 "it posts publicly by itself each week, from Tuesday, January 5"); weeks before Jan 5 never post (`FIRST_WEEK`).
  Rehearsed on GitHub Jan 1 with posting off: built in under 5 minutes, nothing posted.
- [x] **N6. In-game events in the shows (Kevin, Dec 23: "we should also mention in game wow events? like winter veil etc in episodes when they start when they end important things to do in the event or things not to miss").** An IN-GAME EVENT card in the daily (first day, the two days before the last, last day) and the weekly Short, an event segment in the podcast (dates, highlights, what not to miss before it ends, the event basket's moves), and first and last-day hellos. Facts only from Blizzard's post via `src/data/events.json` highlights (Winter Veil from news 24315750, its WoW: Forever section); basket moves only from our prices, no causes, no advice. `media/game_events.py`. Switch `GOLDCANDLE_EVENTS=off`. Stills: `goldcandle-roadmap-2026-12-23/events/`. Who: Claude. Size: M. Done: merged Dec 23 (PR 400). Dec 26, merged (PR 454, Kevin: "Merge all six"): the French weekly says the event with its French name, Blizzard's dates and one thing to do (`french.event_scene`, `show_fr.py`), and the long weekly gives the podcast's event segment its own name and cards (`long_weekly.event_card`). After merge: look at the Tuesday Dec 29 French show (event ends Saturday, January 2).
- [x] **N5. Spotify for the podcast.** After the first public episode (Tuesday Dec 29), claim the show on Spotify for
  Creators with the feed `https://data.kcaron.top/podcast/feed.xml` and the code Spotify emails to kcaronprojects@gmail.com.
  Kevin, Dec 23: he'll connect that Gmail so a session can paste the feed and read the code; accepting Spotify's terms stays
  his tap. Then Apple Podcasts (optional, free). Who: Claude, with Kevin's one tap. Size: S. Done: both shows are live on Spotify since Dec 25 (GoldCandle Weekly and Semaine en Or; the links are in `media/shows.py`).
- [ ] **N7. Semaine en Or, the French podcast.** Kevin, Dec 24: "we create podcast in frnech and I nglish two shows". Its own
  show beside GoldCandle Weekly: Grix and Mags in Québécois (`media/podcast_fr.py`), written in French from the same verified
  recap, own feed (`podcast-fr/feed.xml`), title and night-blue cover, Wednesday from 5 AM Toronto. Every line is heard back by
  a French recogniser and read again when it blurs. Who: Claude. Size: L. Status: built and merged Dec 24
  (PR 423), off. Samples: Kevin's project files, `goldcandle-podcast-fr/`. Left:
  - [x] Mags's French voice: Kevin, Dec 24: "Voice 1", the deep one of the first episode (`media/assets/voices/fr/mags.mp3`).
  - [x] Going public, first on Wednesday Dec 30: the switch file `GOLDCANDLE_PODCAST_FR_AUTOPOST` on main (Kevin's yes). On since Dec 24 (PR 430).
  - [ ] After its first public episode: submit the feed to Spotify as a second show (as N5; terms and code are his).
  - [ ] Blizzard's posts are in English, so the French show names only their kind and day. Later: a checked French summary.
  - [ ] Zip and Fenwick in French (two more Québécois goblin voices), if Kevin wants the whole crew.
  - [ ] A line for the French podcast in the French video's description, once its feed is public.
- [x] **N8. Podcasts start on time.** Found Dec 24 while checking Dec 29: both shows' runs hung on GitHub crons, and here those
  lag by hours or are skipped (the half-hourly catch-up cron ran 4 times in 20 hours). `media/podcast_start.py` and
  `goldcandle-podcast-start.yml` start each show on the collector's signal once its recap is out, once a week, from this
  week's recap only. Also fixed there: the harbour bed could come out one sample short of the cold open and crash the mix after
  every line was read (about 1 week in 16, both shows). Who: Claude. Size: S. Status: done, merged Dec 24 (PR 423).
  Check on Dec 29 that the first episode came out between about 1 and 2 PM Toronto.
- [x] **N9. A quicker podcast.** Kevin, Dec 24: "the podcast seem pretty slow [with] breaks between words bells etc". Both shows:
  the next host comes in while the bell rings (a segment change took 3.2 s, now 1.0 s), long breaths inside a line are
  shortened, the silence around each line is cut, and the voices read a touch faster at the same pitch (English 7%, French 4%,
  as those voices are already quicker). The Dec 22 week: English 8:44 to 7:19, French 6:49 to 5:46, not a word less. Who: Claude.
  Size: S. Status: done, merged Dec 24 (PR 431); Kevin: "yes keep faster pace for every episode".
- [x] **N10. This week's episodes today.** Kevin, Dec 24: "love the new shows, should we post these today?", then "Yes, post both
  today". `goldcandle-podcast-post.yml` posts the two reviewed files (week of Dec 22, faster pace) from a podcast-previews commit
  to their feeds with the weekly checks; nothing is rebuilt. The Dec 29 and 30 runs look only for their own week, so they still
  come out. Then both feeds go to Spotify (account, terms and code are Kevin's step). Who: Claude. Size: S. Done Dec 24 (both runs green); Spotify is N5.

### Phase 15: alerts with real analysis (Kevin, Dec 23)
Kevin, Dec 23: "review the latest alert video that went live the script seems very basic, no analysis no stats othrr that
repeating that one item went up 193% 2 or 3 timed". The Dec 23 Magic Dust Price Alert (show run 388, commit 8858be4, before
PRs 406 and 407) said the 193 percent in its hook and again in its only story, and the sales line was cut for time.
Labelled A1, A2 ... so they never clash with other numbers.

- [x] **A1. The alert says the figure once and then analyses it.** Hook: the percent. Then the price against its usual price
  this week, a PRICE TRAIL card from the item's own hours (the price a day ago, how many hours in a row it has sat 50
  percent or more from its average, its week high or low, the last day's hourly line), and the sales against a normal day
  this week with the listings, then Grix's call. Alerts get the daily's length (40 s aim, 48 s most). Raid prep and the
  faction gap no longer repeat the hook's percent either (the gap says each side's sales a day instead). Preview:
  `studio3d/alert_preview.py` and workflow `goldcandle-alert-preview.yml` (text only, never posts). Who: Claude. Size: M.
  Status: done, merged Dec 23 (PR 411). Left: read the first real alert made with it.
- [x] **A2. Related items.** Merged Dec 26 with A3 (`media/alert_context.py`; PR 453, Kevin: "Merge all six"); look at the first alert that carries a card. SAME RECIPES card: what the
  alert's item is made of, or what is made with it, when that moved 10 percent or more the same way in the same 24 hours (real
  case, Dec 24: Cerulean Dye up 53 percent, its Frilled Lichen up 29). From `src/data/recipes.json` and each item's hourly
  rows; vendor items, copper prices and items that hardly sell are left out. No collector change was needed. Who: Claude. Size: M.
- [x] **A3. Whether it holds.** Merged Dec 26, same PR (453). PAST JUMPS card: how often the item's daily price sat 50 percent or more from
  the week before, and how fast half of that was gone (real cases: Scorpok Pincer, Dec 25: twice before in 38 days, half gone by
  the next day both times; Elemental Earth: 3 times, within 2 days). Past facts only, no forecast. The alert keeps its length: when
  time is short the PRICE TRAIL goes first. `GOLDCANDLE_ALERT_CONTEXT=off` turns both off. Left out on purpose: naming an in-game
  event or Blizzard change of the same day, because next to a jump it reads as the cause. Who: Claude. Size: M.

### Phase 13: whole-show audit for a professional finish (Kevin, Dec 22)
Kevin, Dec 22: "a total system audit with your recommendations after todays work, go over all animation, scripts, decore,
models and make sure everything is perfect and ready to call professional". Labelled P1, P2 ... so they never clash with other
numbers. Proposals only: nothing here is built until Kevin picks. Ranked by how much each holds the show back, then effort.

Looked at: the 34 s GitHub test daily of Dec 22 (run 50990594104, anchors branch), the 15 s real-Grix studio clip and the
21 s anchors clip (stage only), frame by frame and in 3 s lip strips; loudness with ffmpeg; the script code on `main`
(`line_bank.py`, `show_script.py`, `show_lines.py`, `produce.py`, 1,680 lines scanned for later-expansion names, none found;
`test_line_bank.py`, `test_show_lines.py`, `test_show_script.py`: 52 passed); `media/release.py`. Not yet seen: a show rendered
from today's `main` with the studio, emotes and line bank together; the first are raid prep (public 4:30 PM) and the daily
(6 PM) on Dec 22. Not judged: how the voices sound to a listener. Annotated stills: Kevin's project files
`goldcandle-audit-2026-12-22/`.

- [x] **P1. Calls can be 10 hours old when they air.** The daily reads its data at about 7:30 AM and goes public at 6 PM
  (`media/release.py`); raid prep reads at 12:30 PM and airs at 4:30 PM. Grix's call ("sellers, list now") is then up to 10 hours
  old, and nothing checks the price again before posting. Fix: start the daily from afternoon data (renders take 60 to 80 min, so
  a 2:30 PM start still leaves 2 hours for a restart), and at publish time read the lead item's price once more; if it gave back
  more than half its move, hold the post and raise an alert. Severity: high. Size: S to M. Status: merged Dec 22 (PR 295). Done (Dec 23 check).
- [x] **P2. The host is a small circle for about half the show.** In the test daily, chart cards fill about 16 of 34 s with Grix
  in a 230 px circle and only a blur below the ticker (still 1). Item 13 is built and merged behind `GOLDCANDLE_SIDE_CHART`, off.
  Turn it on for the lead story, measure the render time and show Kevin a still. Severity: high. Size: S to try, more render
  time. Status: merged Dec 22 (PR 309, on). Grix's ear at the left edge: PR 314. PR 302's shorter lead line skipped the lead chart: PR 319. Both merged Dec 22 after a test render: the chart is back beside Grix and both ears sit inside the frame. Done (Dec 23 check).
- [x] **P3. Talking through a fixed grin.** Over 3 s of speech Grix's mouth opens and closes inside a held grin: no rounded
  shapes for O, OO, W or U, and the smile never relaxes (still 4). Lower the smile while speaking (keep it on pauses and
  reactions), add rounded and F/V shapes to the viseme map, and blend each shape 40 ms into the next (A10). Severity: high.
  Size: M. Status: merged Dec 22, PR 306 (co-articulation plus the grin easing while he talks); the rest of the grin is in the model's resting mouth, for the Grix look work. Done (Dec 23 check).
- [x] **P4. Graphics that match the goblin world.** Covered by V1 (top band, in progress Dec 22) and V3 (graphics kit, open).
  Add to V3: the yellow diagonal wipe between shots is a flat app-style swipe; replace it with one kit transition (a brass
  shutter or a coin spin) used by every cut that needs one. Severity: high. Size: M with V3. Status: proposal. Done: brass shutter on cuts merged Dec 23 (PR 352), with V1 (PR 303) and V3 (PR 300).
- [x] **P5. Two different Grixes in one Short.** The first-second title card (Kevin's cards in `media/title-art/`) shows a painted
  Grix; the rest of the show is the 3D model, with a different face, nose and colours (still 5). Offer Kevin a version of each
  card with Grix rendered from the 3D model in the studio light, same lettering, to compare; his cards stay unless he picks the
  new ones. Severity: medium-high. Size: S. Status: closed Jan 1, 2027: Kevin's painted cards stay as they are (his go on that day's list).
- [x] **P6. The opening wide shot makes Grix tiny.** In the studio clip Grix is about 8% of the frame height and the bottom 40%
  is empty floor, while he says "Welcome back to GoldCandle, Grix here" (still 2). End the crane closer (Grix about a quarter of the
  frame height), or open on Grix and use the room as a 1 s cutaway. Severity: medium. Size: S. Status: passed to the studio work (PR 294 owns the camera files). Done: merged Dec 22 (PR 294, crane_end).
- [x] **P7. The lead figure is said three times in 9 seconds.** Title card "+93%", hook "Up 93 percent in a day: Masterwork
  Target Dummy", then the story "Biggest gainer in 24 hours: Masterwork Target Dummy. It jumped 93 percent". The item name is
  heard or read four times. In a 25 to 35 s Short the story line should add what the hook didn't (the price, sales a day, the
  week's range), not repeat it. Severity: medium. Size: S, with the number checks kept. Status: merged Dec 22 (PR 302); daily and weekly only since PR 319 (merged). Done (Dec 23 check).
- [x] **P8. Heads on a busy wall in team shots.** In the wide team shot the heads sit on the lit screen wall with no separation,
  and Grix reads small and far behind the curved desk (still 3). V2's shallow focus helps close-ups; for team shots also dim the
  wall screens behind heads (or lower the camera so heads sit on the dark arch) and try item 47's tighter pairs. Severity: medium.
  Size: S to M. Status: passed to the studio work (PR 294 owns the camera files). Done: wall dimmed behind heads (PR 294, Dec 22) and a clear screen wall (PR 345, Dec 23).
- [x] **P9. Fenwick's hands and Mags.** Fenwick's resting hands float over the curved desk (A5, still 3), and no show since
  Dec 21 has had Mags (A8), so his emotes, lights and close-up are untested. Severity: medium. Size: M. Status: open as A5 and A8. Done: guests' hands on the curved desk (PR 311) and Fenwick at the desk (PR 324), merged Dec 22; Mags checked in the Dec 22 raid test show (A8).
- [x] **P10. Skin and faces.** Grix's skin is one flat lime, his nose reads as a separate beige piece, and Fenwick's head is large
  for his shoulders in his close-up. The Grix friendly-look work (anchors thread, Dec 22) covers Grix; check Fenwick, Zip and Mags
  against the same look once it lands. Severity: medium. Size: M. Status: built Dec 26, branch
  `claude/goldcandle-faces`, merged Dec 26 (PR 456, Kevin: "Merge all six", after the stills): `studio3d/team_look.py` (stage pass, guests only) gives
  Zip red-orange hair instead of salmon and a plain shirt front, Mags dark hair and a red suit at the shoulders instead of
  grey and pink, all three one clean brow each instead of a row of beads, and a softer nose edge; Fenwick's head is a tenth
  smaller on wider shoulders (`news_team.py`). `GOLDCANDLE_TEAM_LOOK=0` turns the stage pass off. After merge: look at the
  first price alert, raid prep and Blizzard news show. Stills: `goldcandle-solo-2026-12-26/`.
- [x] **P11. 15 pictures a second.** Goblins still move at 15 shown twice while graphics move at 30. Item 15 (RIFE) is merged
  behind a switch; Kevin compares 10 s both ways. Severity: medium. Size: S to decide. Status: on since Dec 23 (Kevin: "yees dadd the smoother motion"); about 25 more minutes per show; `GOLDCANDLE_RIFE=off` turns it off.
- [x] **P12. Time words that don't fit the posting time.** Banks say "tonight", "Evening, goblins" and "Quite the morning", but
  alerts and news post the moment they are ready, at any hour. Tag such parts with a time of day and pick them only for shows
  that air then. Severity: low. Size: S. Status: merged Dec 22 (PR 305). Done (Dec 23 check).
- [x] **P13. Captions move around.** Captions sit above the head in close-ups, on the desk in room shots and beside the circle in
  chart scenes. One fixed band (V6). Severity: low-medium. Size: S. Status: open as V6, with the captions work. Done: one caption band, merged Dec 22 (V6, PR 299).
- [x] **P14. Ears cut by the frame.** In most Grix close-ups both ear tips leave the frame. The ears are the goblin silhouette;
  frame the close a little wider, or keep one ear inside. Severity: low. Size: S. Status: proposal. Done: merged Dec 22 (PR 314, beside the chart) and Dec 23 (PR 355, close-up).
- [x] **P15. Check the first real shows of Dec 22.** Raid prep (4:30 PM) and the daily (6 PM) are the first shows with the
  studio, emotes, line bank and new sound together. Check each for clipping, hands, the verdict cut, decor per camera, the
  intro level under Grix's real voice (item 43, `INTRO_GAIN`) and loudness (-14 LUFS, peak under -1 dB; the test daily
  measured -14.0 and -1.1). Severity: needed before calling it done. Size: S. Status: open. The real renders sit in run files
  this session can't open, so private copies of the Dec 22 daily and raid prep render on branches `claude/today-check-*`; paused
  Dec 22 evening so live shows get GitHub's machines first. Overtaken: real shows were watched frame by frame on Dec 25, 27 and 28 (P27, P28, P29).
- [x] **P16. Grix's first words lost under the opening (Kevin, Dec 22: "grix voice starts of un audible with the intro sound").**
  The opening was still ringing at half level and the title whoosh peaked on the first word. Status: merged Dec 22 (PR 337): the
  opening fades out just before the first word and the whoosh is gone by then. First heard in a full show: the Dec 23 daily.
- [x] **P17. Full item names on the chart card (Kevin, Dec 22: "make sure we see full item names in video").** The narrow card
  beside the anchor cut long names ("Masterwork Target…"). Status: merged Dec 22 (PR 342): a name that would be cut goes on two lines.
- [x] **P18. Qwen voices crashed the show (found Dec 22).** The first two shows planned with the Qwen voices (PR 321) lost their
  GitHub runner while speaking, twice each. Status: merged Dec 22 (PR 335): shows use the Kokoro voices unless the repository
  variable `GOLDCANDLE_QWEN=1` is set. Left: find why (likely memory) before turning Qwen back on.
- [x] **P19. Python check depends on the clock.** `test_render_guard.test_nerfs_render_first_newest_first` failed after 18:18 UTC
  Dec 22. Status: fixed on main by PR 325 (clock pinned).
- [x] **P20. Price moves never hold a post (Kevin, Dec 23).** WoW Forever prices move fast, so P1's hold for a call that no
  longer fits made shows wait. Now: every price card and every description and caption say "Prices as of 7:00 AM ET"; a call
  whose price moved posts anyway with "Price has moved since this show: <item> is now <price>" in the description, caption and
  a comment from the channel (YouTube can't pin it by app: one tap in Studio); a show waits only when the price data can't be
  read or is over 6 hours old. Status: merged Dec 23 (PR 389). Before that (PR 385, Dec 23) the check never ran.
- [x] **P21. More information in each show (Kevin, Dec 23: "a couple items, or see more indexes ... analyse if we can improve
  usefulness of shows"; he picked all five).** Before: every Short named one item and the GoldCandle 100; a sector only when
  it moved 5% or more; raid prep one flask of three. Now: the daily and weekly Short say the lead mover, the biggest mover the
  other way, an index board (GoldCandle 100 plus the three sector indexes that moved most) and one money tip (cooldown pick,
  flip of the day, flip scorecard or top craft); raid prep says its index and one card with the top three items and prices;
  no tradeskill aside and the shortest hellos. Length: daily and weekly aim 40 s by estimate (about 45 s voiced), raid 30 s;
  each extra second posts about 3 to 4 minutes later. `GOLDCANDLE_MORE_INFO=off` gives back the old Shorts. The long
  horizontal weekly (roadmap thread) reads the same index board, second mover and flip scorecard. Status: merged Dec 23 (PR 397).

- [x] **P22. Polish round (Kevin, Dec 23: "another polish round of the video rendering and models").** Looked at: the
  Dec 23 private raid test (the newest code, PR 383) frame by frame, today's daily check copy, and Grix's close-ups in a
  local Blender 4.5 render of a saved stage scene. Merged Dec 23 (PR 409) on Kevin's "Merge 408 and 409": (a) index stories on the big screen draw the published hourly index as a line instead of two flat bars,
  whose light grey BEFORE bar read as a blank white panel behind the anchors once the emerald glow boost landed;
  (b) a line shot on the speaker alone, after someone else's line, starts the turn to the lens 0.45 s early
  (`show_gaze.TURN_LEAD`), because the raid verdict's tight shot opened on Grix in profile still looking at Mags;
  (c) long item names split into two even lines before any smaller size or ellipsis (main's check cut "Arcane
  Protection..." on GitHub's machine after PR 383); (d) Grix's peach nose and pink inner ears fade into the skin over a
  few edge rings (`grix_wow_look.feather`, `GOLDCANDLE_SOFT_NOSE=0` off), so the nose no longer reads as a separate piece.
  Checked in a private raid test on GitHub (run 51438456749, 24 s, posted nowhere): the screen shows the index line, Mags
  faces the lens from the first frame of his shot, the nose edge is softer. Stills: `goldcandle-polish-2026-12-23/`. Left for later: the room shot (open, team quad) shows the anchors at about a
  tenth of the frame height with the lower third dark floor; Grix's glasses arms reach out to his raised ear roots, which
  reads as a wire past his face from the front (checked: moving them in against the head changes nothing from the front,
  so it needs a look change, such as shorter arms that end at the hair line, for Kevin to pick); Grix's skin is still one
  yellow-lime next to Mags's grass green (P10). Size: M.

- [x] **P24. Polish round 3, overnight (Kevin, Dec 23 night: "keep working throught the night"; the three items P22 left).**
  Parts a, b and c merged Dec 24 (PR 414, Kevin: "merge eveything you did lsst night"), each checked first in a local
  Blender 4.5 render of a saved stage scene: (a) in team shows the opening crane lands on the middle of the seated heads
  with a metre to spare each side, lower, so Grix and Mags are each about a quarter of the frame and the desk fills the
  bottom (`show_shots.GROUP_*`, `GOLDCANDLE_GROUP_CRANE=0` goes back); before, it backed off from Grix until Mags fitted and
  each was about a tenth of the frame over dark floor; (b) after the hair-line cut, each glasses arm ended a centimetre off
  the skin over the raised ear root, a gold wire hanging beside his face; the end of each arm now bends back into the
  head as if it ran on behind the ear (`grix_hair_ears.tip_sink`, `GOLDCANDLE_GRIX_ARM_TIPS=0` off; clear on the saved
  scene, barely visible from the front in the first GitHub test, so still open: Kevin to pick shorter arms that stop at
  the face, or arms hidden from the front); (c) Grix read mustard
  yellow next to Mags's forest green; his skin turns a little toward olive green and a touch richer, still yellower than
  Mags, while the peach nose and pink inner ears keep their colour (the first test had turned the nose green too)
  (`grix_wow_look.SKIN_OLIVE`; `GOLDCANDLE_GRIX_SKIN=warm` brings back the Dec 22 skin, Kevin's choice). Stills:
  `goldcandle-polish-2026-12-24/`. Still open: a hard-edged lighter patch on the lower half of Grix's nose and a round one
  on his left cheek in the Dec 23 renders, not seen in the older saved scene, so likely a reflection of one of the new
  set's lights; needs a look at which light. Dec 24: the nose patch was the vignette's small bright oval (P25 a). Still
  open: the glasses arms look choice (b) and the cheek patch, if it is still there after P25. Size: M. Status: merged Dec 24 (PR 414). Closed Jan 1, 2027: the glasses arms (b) stay as they are (his go on that day's list).
- [x] **P25. Light oval and arm bends (Kevin, Dec 24: "a lighter oval near the centrr of the video especially when on grix
  face" and "the coin flip animation has grix arms bend in the wrong way, make sure animations dont revers hand or arm
  bends in un natural ways").** Merged Dec 24 (PR 433, Kevin: "Merge the video fix"). (a) The oval: the
  grade's vignette (`show_grade.py`, Dec 22) set its size and blur on settings Blender 4.5 no longer reads (an Ellipse
  Mask's "width" is now the node box's width), so it rendered as Blender's default oval, 20% by 10% of the frame,
  hard-edged, in the middle of every show (Grix's nose in his close-ups) and about 12% brighter than the rest. Size and
  blur now go to the node's sockets, the oval covers the frame with a soft edge, and the frame keeps the brightness it has
  had since Dec 22 (`FRAME_LEVEL`). (b) The coin flip: the arm solve swung the forearm the shortest way to the hand, so
  the elbow folded 32 to 37 degrees sideways out of its hinge (the rub and point gestures 12 to 15). Every gesture,
  habit and emote pose now turns the upper arm about its length and folds the elbow about its one hinge axis
  (`grix_motion.Hands._hinge`; `GOLDCANDLE_ELBOW_HINGE=0` goes back): under 1 degree sideways in every pose, hands in the
  same places. (c) Check: `joint_check.py` walks every frame of every show after all arm keys and reports each anchor's
  worst elbow (backward, sideways, over-folded), wrist and finger joint in the stage log ("STAGE joints"); tests in
  `test_joint_check.py`. On the Dec 22 saved scene it found, besides the elbows, a wrist folded 99 degrees (Grix, a two-shot)
  and 86 (Mags, his close-up) and finger joints bent back 33 to 42 degrees. Dec 26: the check on the newest shows (daily, polish six and price alert of
  Dec 25 and 26) is clean for Grix, and `joint_check.fix` brings Zip's forearm, the one thing over a limit, inside it (106 to 91
  degrees, tried on the Dec 25 alert's own scene). Left: turn on
  `GOLDCANDLE_JOINT_STRICT=1` for test renders. Stills: `goldcandle-polish-2026-12-24b/`. Size: M. Status: merged Dec 24 (PR 433).
- [x] **P26. Real movements vs ours (Kevin, Dec 24: "reseaech real movements and compwre eith our animationd i dtill have a
  feeling the rotations are the erong way").** Branch `claude/goldcandle-natural-arms`, merged Dec 24 (PR 434).
  Every Grix gesture and emote measured joint by joint, both arms, against normal ranges (Luttgens & Hamilton via WikEM:
  elbow 0-140, forearm 80 each way from thumb-up, wrist 60 forward and back, 20 toward the thumb, 30 toward the little
  finger) and against how a thumb coin flip is done (wikiHow: a loose fist, thumb up and tucked under the index finger,
  coin on the thumbnail, the thumb snaps up as the hand lifts). Left and right measure the same, so no mirrored axis.
  Wrong: (a) the coin flip turned the forearm about 175 degrees to get the palm up beside the jaw, with the elbow lifted
  65 degrees out to the side and the wrist bent back 48; it is now a fist beside the chest, elbow down by the ribs
  (27 degrees out, folded 116), forearm about thumb-up (33), wrist about straight (-5), the coin on the thumbnail, still
  inside the close-up; (b) the fist pound turned
  the forearm 157-162 degrees, now held at palm-down (85); (c) open palms and the shrug were turned 106-108 degrees, now 90;
  (d) the points, "see you", finger-up, laugh and wave tipped the wrist 41-56 degrees toward the little finger and the
  low fist pump 56 toward the thumb, now within 35 and 20 (`arm_checks.limit_hand`, used by every pose's hand); (e) in
  every fist and point the ring and little fingers' middle joints bent 40 to 80 degrees backward: each finger joint
  turned about its own bone crossed with the palm normal, and that axis flips once a finger has curled past about 90
  degrees, so the next joint folded the other way. Fingers now fold about the hand's one knuckle axis
  (`grix_motion.Hands.curl`), and the coin flip's fist closes fully (knuckles 80-90, middle joints 95-100). The joint
  check (P25 c) now also fails a frame whose forearm is turned past palm-up or palm-down or whose wrist tips too far
  sideways, and measures finger joints about the knuckle axis (on the Dec 22 saved show it now finds the backward
  fingers, 58-61 degrees, a forearm turned 175 and a wrist tipped 48; PR 433's GitHub test of today's daily showed
  elbows at most 4 degrees sideways). Still open: the same table for Mags, Fenwick and Zip (they share these solvers, so the limits already
  apply); a check of the order of the moves over each gesture (shoulder leads, hand follows). Stills:
  `goldcandle-polish-2026-12-24b/natural-arms/`. Size: M.
- [x] **P27. Six polish fixes from the Dec 25 rewatch (Kevin, Dec 26: "rewatch the videos and what can we polish?", then
  "Build all six").** Branch `claude/goldcandle-polish-six`, merged Dec 26 (PR 441). (1) The screen wall read through
  above the top strip and behind seated heads: the band above the strip is now near-solid dark (`show3d.TOP_DARK`), and on
  close shots the wall's words and bars leave the frame (`show_shots.quiet_on_close`), the soft chart lines stay. (2) The
  sign-off card covered Grix's chin: it is now one row under the ticker (`show3d.SUB_BOX`); the coin-flip fist sat half
  under the ticker: it flips at shoulder height (`hand_polish.FLIP_AT` z .60). (3) Card names were cut ("Elixir of M…"):
  prices shrink a little first, then names go on two lines; card notes get two lines. (4) The price alert said +65% and
  +77% under the same "vs 7-day average": both are right (vs the 7-day average, vs a day ago), and the second card now
  says "VS 1 DAY AGO" with "a day ago" on its line; the label no longer runs into those words. (5) Cards held 9-10 s: a
  card up more than 7 s gets a short cut back to the speaker at a pause near the middle (`show3d.hold_breaks`). (6) Guests'
  arms: Mags's elbow 13 degrees sideways and forearm -95, Zip's forearm 106: a fix pass after all arm keys
  (`joint_check.fix`) spins the forearm into the elbow's plane and turns forearms back inside the range (switch
  GOLDCANDLE_JOINT_FIX=0). (7) Kevin on the newest price alert: "alot of transitions, and a missing label nesr the start": the brass shutter
  played on every change of shot (six in 36 s, two 0.6 s apart at the sign-off); now only where another anchor takes over, at most one
  every 4 s (`show3d.wipe_cuts`), and no 1 s reaction cut between two cards of the same anchor. Near the start the strap
  folded to "BREAKING +65%" and dropped the item's name; the slim strap keeps it, and the wall's bar labels behind Grix
  leave the close-up (1). Stills: `goldcandle-polish-2026-12-26/`. Size: M.

What already holds up: every spoken figure is checked against its data; 1,680 bank lines name no later-expansion place or
character; loudness is on target; captions, cards and the coin stay clear of faces (items 2 and 3); the studio set reads as a
real goblin room.

- [ ] **P28. Polish round from the Dec 27 rewatch (Kevin, Dec 27: "analyse most resent goldcandle videos posted and polish
  round").** Watched frame by frame: the daily and the price alert of Dec 26 (both made after the six Dec 26 changes) and the raid
  prep of Dec 25. Sound levels measured (about -14 LUFS, peaks under -1 dB); the voices themselves were not listened to. Holding from
  earlier rounds: no light oval, clean top band, coin above the ticker, one shutter per change of speaker, arms natural in every frame
  seen. Status: merged Dec 27, one PR per letter (Kevin: "Merge the video fixes"); [ ] look at them in the first shows after. Before and after stills:
  `/mnt/project-files/goldcandle-polish-2026-12-27/`. Who: Claude. Size: M.
  - [x] **P28a (PR 461).** The daily said twice that a flask at 11 gold was at "its daily high" while its own card showed 25g 76s
    earlier that day. A high or low is now said only when the card's line agrees. An alert also said half of each past jump was gone
    "within 19 days both times" (it was 19 days, then 1): each jump gets its own figure. A move of 5% or more is never "steady".
  - [x] **P28b (PR 462).** The alert's folded bar lost the item name again ("BREAKING +72%"): it always names the item now, the hook's
    question gets its caption, and "AI anchors & voices" no longer touches the gold line.
  - [x] **P28c (PR 463).** Chart words printed on top of each other and on the line ("END OF DAY PRICE" over "START OF DAY"): each word
    is drawn only where it clears the line, and the words are true at any hour ("24 HOURS AGO", "LATEST PRICE").
  - [x] **P28d (PR 464).** The voice said "about 1" and "up 4" while the card read +1.3% and +3.5%: it says the card's figures, the row
    it speaks of lights up, and the line is shorter.
  - [x] **P28e (PR 465).** Zip's close-up: the flat green slab and the cut-off "MARKET NOW" behind him are gone, and the captions pass above his
    eyes. Check on air: the first price alert after the merge.
  - [x] **P28f.** The faction show's price card (Dec 27, Kevin: "Fix the price card"): on the narrow card the first bar covered HORDE and
    the second one the sales line. The bars get their room now: a short name stays on one line, the headline shrinks if it must,
    and the bars turn thinner last. A test holds every word clear of the bars. Check on air: the faction show of Sunday Jan 3.
  Later, not built: [ ] move the index board later in the daily, or drop it on quiet days, if the retention curve still falls there
  (Dec 21 lost the most viewers on it); [ ] the opening on yesterday's call holds today's story back about 7 seconds, look at its
  retention before changing it (Kevin approved it Dec 26); [ ] the lower third of the frame is empty while a card is up; [ ] candles
  still stand partly behind Grix's head; [ ] see Mags (raid prep, Dec 29), Fenwick and the French weekly (Dec 29) on air.
- [x] **P29. First videos after P28, and a fuller look at the week (Kevin, Dec 27, 9:30 PM: "analyse latest videos and anything we
  should polish or modify or change?").** Four frames a second through the Dec 27 faction show, daily and price alert, the Dec 25 raid
  prep and the Dec 23 Rogue news; cuts, words per second, loudness and spoken prices checked against the data. P28's five fixes hold.
  Three new mistakes, built, one PR per letter, all merged Dec 28. Stills: `/mnt/project-files/goldcandle-polish-2026-12-28/`.
  - [x] **P29a (PR 468).** The alert said "It jumped like this once before in 40 days" right after a line with five jumps that week: the hours of
    the week are counted first now ("It already jumped like this 5 times this week. Each jump was over within 4 hours.").
  - [x] **P29b (PR 469).** Grix's ear, 11 cm from the lens, swung over Zip's face twice: nobody else is in front of the camera on his close shots.
  - [x] **P29c (PR 470).** "That is its daily low" at 17g 74s, an hour after 17g 40s: only said when no hour on the card was lower.
  Five bigger changes, built overnight on Dec 28 as stills, one PR per letter, all merged Dec 28 too. Raid prep's cut item names
  ("Flask of S...") were on the first list by mistake: PR 441 had fixed them on Dec 26, after the raid prep that was watched.
  - [x] **P29d (PR 471).** Captions split "twenty four hours", so "four hours." stood alone: "24 hours" stays together.
  - [x] **P29e (PR 472).** The daily's top item got no price card when its line was short (Loom, Dec 27; the faller got one): the line opens
    on the card.
  - [x] **P29f (PR 473).** The faction show aired one item while its bar promised Blackwater: the best deal on each side, one call for both,
    and the bar names the houses shown.
  - [x] **P29g (PR 474).** The index line, where dailies lost 30, 40, 18 and 4 of 100 viewers, says two sectors (8 s to about 5).
  - [x] **P29h (PR 475).** No hello on ordinary days (3 to 5 s): seven Shorts' curves (39 to 105 views each) had lost 37 of 100 viewers by
    second 10. The room shot stays with the hook's question; the hello stays on holidays, reset days and an event's first and last day.
    After the merge: compare the curves of ten Shorts with these.
  Watch numbers behind this: YouTube views, median: Blizzard news 251 (7 videos), raid prep 96 (3), daily 49 (9), price alert 48 (7).
- [ ] **P30. Review against real news broadcasts (Kevin, Dec 31: "start reviewing latest videos, for a polish round, and comparer with
  bloomberg or other news broadcast and recommend upgarades"). Kevin, Jan 1, 12:10 AM: "Build both" (a, b, c and the six mistakes):
  **merged Jan 1** on his "Merge them now" (PRs 481 to 487); first shows with them: raid prep and the daily of Jan 1; d to j stay proposed. Looked at: 14 videos (Dec 22 to 31),
  the watch curves, hourly prices, and the Internet Archive's TV pages of Bloomberg Surveillance (Nov 30), CNBC Closing Bell (Jul 14) and
  Fox Business (Jun 9): one picture a minute and the words, no sound or cuts. Stills: `/mnt/project-files/goldcandle-review-2027-01-01/`.
  Mistakes, worst first:
  - [x] **P30-1.** Dec 31's "biggest gainer" (Felblood Soul Bag, +55%) was only back at its usual price (17g, 7-day average 16g 60s) and 15% down
    over seven days. One of the last five daily top items. Files: `media/produce.py`. Fixed by P30a (PR 481).
  - [x] **P30-2.** The card leaves while its number or item is read (daily Dec 29, 30, 31, raid prep and weekly Dec 29). Kevin picked these
    breaks on Dec 26, so keep them and move them into a pause. File: `studio3d/show3d.py` (`react_cuts`, `hold_breaks`). PR 484.
  - [x] **P30-3.** The hello still sits between headline and price on holidays, reset days and event days. File: `studio3d/show_script.py` (`hello_day`). Fixed by P30b (PR 482).
  - [x] **P30-4.** Raid prep's title said "pricier" (+3.9%) and its call "Little change". Files: `media/thumbnail.py`, `studio3d/show_verdicts.py`. PR 485.
  - [x] **P30-5.** Semaine en Or has no buy or sell call, and a filler line. File: `media/french.py`. PR 486.
  - [x] **P30-6.** "Gifts wrapped" closed 5 of the 14 videos; Mooncloth was the cooldown pick two days running (Dec 29, 30). File: `studio3d/line_bank.py`. PR 487.
  Upgrades, best first (size, risk; the broadcast behind it):
  - [x] **P30a (PR 481).** The week behind the jump: seven-day line and usual price (M, low; Bloomberg's one-year chart beside the day's).
  - [x] **P30b (PR 482).** No hello on any Short; the holiday or reset goes to the date line and the goodbye (S, low; Fox: market first, name after).
    Ten curves lost 4 to 40 of 100 viewers during the hello; Dec 28, the first daily without it, kept about 75 at 15 s (43 views).
  - [x] **P30c (PR 483).** The reason in the headline, only when sales are 2x the usual, listings half of it, or a hotfix names the item: 18 of 80
    jumps of Dec 27 to 31, 25 of 201 quiet days. "Listings ran dry" on its own proves nothing: 61% of flat items lose three quarters of their listings in some hour of
    the day too (M, medium; CNBC "IBM craters after Q2 warning").
  - [x] **P30d.** The big money story: most gold traded with a move of 8% or more (M, low; CNBC opens on names viewers own).
    Built Jan 1 as a draft (Kevin: "continue with all the work"): it leads the daily and the biggest mover comes second; no such item, no change.
    `produce.big_money`, off with `GOLDCANDLE_BIG_MONEY=off`. Picture: `goldcandle-built-2027-01-01b/1`. Merged Jan 1 (Kevin: "Yes, do both").
  - [x] **P30e.** Yesterday's card beside Grix from the first second (M, low; CNBC's guest and chart side by side).
    Built Jan 2, 2027 as a draft (Kevin: "do the show"): while Grix opens on yesterday's call, that item's card (price then, now, the move,
    its hours between) stands beside him in place of the strap; same words, same seconds, no extra render time, and today's hook still
    comes right after. `show3d.call_card`, off with `GOLDCANDLE_CALL_CARD=off`. Look at: the first 6 seconds of the next daily, and the share still
    watching there against P28's note. Picture: `goldcandle-show-ideas-2027-01-02/4 yesterday's card`.
  - [x] **P30f.** Grix's running score of calls, misses too (S, low).
    Built Jan 2, 2027 as a draft (Kevin: "do the show"): "LAST 7 CALLS JUDGED 4 RIGHT 2 WRONG 1 FLAT" on the strap of yesterday's call, from the
    third judged call on, on screen only. Each daily carries the calls judged on air in its own plan (`track_record.keep_score`). Off with
    `GOLDCANDLE_SCORE=off`. Look at: the strap of the second daily after the merge (the first has two calls at most). Picture: `goldcandle-show-ideas-2027-01-02/3 score`.
  - [x] **P30g.** Raid prep: tonight's bill in gold against last raid night, in place of index points (M, low; Fox's board of plain numbers). Jan 1: its first show stopped in planning (a fall of 5 to 10 percent was said rounded and only written with its sign); `show_script.check` now traces that, and `test_raid_bill.py` tries every size of move.
    Built Jan 1 as a draft (Kevin: "continue with all the work"): one of each on the night's list, against the same three that raid evening;
    without those hours the index stays. `media/raid_bill.py`, off with `GOLDCANDLE_RAID_BILL=off`. Picture: `goldcandle-built-2027-01-01b/2`. Merged Jan 1 (Kevin: "Yes, do both").
  - [x] **P30h.** A "Next:" tease that adds no time (S, low; Bloomberg's "Coming up"). Built as a draft, January 2, 2027 (Kevin: "do the show"):
    while one story is on, a small tag under the market wire names the one after it ("NEXT Top faller: Black Lotus", French
    "À SUIVRE"), from the show's own later beats, never a figure; none on the hook, the last story or the sign-off. File:
    `studio3d/next_tease.py`. `GOLDCANDLE_NEXT=off` turns it off. To look at: the first daily, whether the tag under the wire
    is clear of TikTok's and YouTube's own text on a phone.
  - [x] **P30i.** A corner countdown to the reset or an event's end (S, low; CNBC's and Fox's clock to the closing bell). Built as a
    draft, January 2, 2027 (Kevin: "do the show"): in the last two days, a small clock under the top strip gives the moment with
    its date ("US weekly reset: Tue, Jan 5, 10 AM ET", "Feast of Winter Veil ends Sat, Jan 2"), not hours left, which would be
    false for anyone who watches later. Daily, faction gap and raid prep; the weeklies, French too, for an event ending that week.
    File: `studio3d/countdown.py`. `GOLDCANDLE_COUNTDOWN=off` turns it off. To look at: the daily of January 3 or 4.
  - [x] **P30j.** Semaine en Or with the English show's faller, sectors and call (M, low).
    Built Jan 2, 2027 as a draft (Kevin: "do the show"; the call itself is P30-5): after Grix's call, the biggest move the other way, the
    market with two sectors, and one money tip when it fits, each on its French card; about 36 to 38 s by estimate, was 26 to 30. The
    in-game event stays last. `studio3d/show_fr.py`, off with `GOLDCANDLE_FR_MORE=off`. Look at: `goldcandle-show-ideas-2027-01-02/5`
    (script before and after, cards), then the first show, Tuesday January 5 at noon: its real length and how the sector line sounds.
- [x] **P23. Views from every account (Kevin, Dec 23: "a clear history of all my social views").** `media/social_log.py` adds
  TikTok, Instagram and Facebook views per post to the daily results log (`social-log.csv` on the `results` branch), read from
  Buffer with the key that already posts; Shorts that left the feed's 15 newest keep their daily row too; and a failed read of
  the branch can no longer start the history over. The owner dashboard's Stats and Videos tabs read both files. Left: check the
  first real run (which networks give Buffer views); followers on these three need each network's own sign-in. Checked Jan 1: all
  three give views, kept every day since Dec 24.

### Phase 14: Kevin's Dec 25 picks ("All five") and the prices the anchors say
One pull request each, so Kevin can say yes to them one by one.

- [x] **G0. Rounding never hides a move (Kevin, Dec 25: "some times it moves a couple silver but anchors says twice a gold
  because of rounding").** The voice still rounds a price that stands alone. When two prices in a story would be said as the
  same amount, or the step between them would sound clearly bigger or smaller than it is, both are said to the silver
  (`media/spoken_money.py` `muddled`, across the lines of one story in `show_script._assemble`; the French podcast through
  `podcast_fr.dits`). An index that moved less than half a percent keeps its decimal instead of "rose about 0 percent". The
  English podcast and the French weekly already said every price to the silver. Real cases: the Dec 25 raid prep ("Flask of
  Supreme Power, about 14 gold; Flask of the Titans, about 14 gold", really 14g 35s and 13g 74s). Who: Claude. Size: S.
  Status: merged Dec 26 (PR 444) on Kevin's word.
- [x] **G1. Grix's track record (script research idea 5).** The daily opens on yesterday's call and what the price did since:
  "Yesterday I said sell Molten Foundry. It's down 13 percent since. Good call.", then "And today, up 51 percent: ...". Right,
  wrong and flat (under 3 percent) calls are told by one rule. The call comes from yesterday's posted daily (its own artifact,
  only when it is up on YouTube), its price must match the item's hourly rows, and both prices are the same 7-hour middle
  price (`media/track_record.py`). Anything missing or slow: the usual daily goes out. About 5 seconds longer, same 48 s
  maximum; the hook's "Stay for my call." question is left out on those days. Cover and title still show today's story.
  Replayed on Dec 13 to 25: 13 of 13 calls right, because most calls are "sell" on a one-day spike. `GOLDCANDLE_TRACK_RECORD=off`
  turns it off. Who: Claude. Size: M. Status: merged Dec 26 (PR 447) on Kevin's word;
  a full private sample came out right ("Yesterday's call: sell Magic Dust. It's down 46 percent since. One for Grix.", 42.7 s).
  Idea for later: a running score ("7 for 9 this week") once there are two weeks of posted calls.
- [ ] **G2. Player-made news on days Blizzard is quiet.** Status: built Dec 26 (`media/player_news.py`), on Kevin's
  "Build player news" after he saw these rules and the sample. Checked once an hour, only when no other show is due and outside
  the shows' hours. Sources GitHub can read: Wowhead, Massively Overpowered and PC Gamer (feeds) and Warcraft Tavern (sitemap).
  It will be rare: tried on every story in those feeds on Dec 26 it found none, and since launch only the Hyjal Summit world
  first is known to pass. Left: [ ] Kevin's OK of the first three (each waits in a "Ready to post" issue and goes to YouTube
  only), then add the file GOLDCANDLE_PLAYER_NEWS_AUTOPOST to main. [ ] The sample's "Numen led for part of the night" line:
  runner-up lines aren't automatic, a session can add one by hand. Rules:
  1. Only on a day with no Blizzard post and no game change to report. At most one a day, its own video, never in the daily.
  2. Only big things players did: a world first, a server-wide event, a big auction house story.
  3. Two separate news sites must report it, within the last day. No story, no video.
  4. Guild names only, never one person's name. No drama, accusations, bans or real-money sales.
  5. Told in our own words. No text or pictures copied; the video's description credits both sites.
  6. It ends on our own auction house number for that day, and never claims the story caused it.
  7. Kevin sees each of the first three before it goes out.
  Sample (Dec 10, reported by Wowhead and Warcraft Tavern; the 28% is our own US PvP Horde raid supply sales, Dec 10 vs Dec 9):
  Grix: "World first! Vexillum cleared Hyjal Summit. Hello, goblins. Grix here, with Fenwick." Fenwick: "All 13 bosses are
  down, and the Wild King fell last. It was close: Numen led for part of the night." Grix: "And raid supplies on our auction
  house? Sales rose 28 percent that same day."
- [ ] **G3. A question ending, tested for a week** against today's subscribe line (item 36, Kevin's words). Every other day
  Grix ends on his own call ("I'm selling. Are you? Tell me below."). Status: merged Dec 26 (PR 448) on
  Kevin's word; runs Dec 28 to Jan 3, then read the result in the results log and ask him which ending stays.
- [x] **G4. Watch time in the results:** where people stop watching. The watch time was never broken: YouTube counts it 2 to 3
  days late. Status: merged Dec 26 (PR 445) on Kevin's word. First reading
  Dec 26: YouTube gives the curve for 7 of the Dec 20 to 23 Shorts (32 to 105 views each, so rough). Biggest losses: the old
  hello and hand-over lines (already gone since item 49) and the index line on two dailies. Next: [ ] once ten or more Shorts have
  100 views, look again and bring Kevin one change; [ ] a line on the owner dashboard, its own yes.
- [x] **G5. Own cover art for Price Alert and Faction Gap.** Status: merged Dec 26 (PR 446) on
  Kevin's word.
- [x] **G6. Script tests that never ran on GitHub (found Dec 26).** Twenty tests in seven files were skipped by goldcandle-checks:
  written below the `if __name__` block (`test_show_script`, `test_chart_react`, `test_joint_check`, `test_line_bank`,
  `test_show_shots`, `test_team_hands`), or in a file with no such block (`test_goblin_polish`). All run now, and
  `studio3d/test_every_test_runs.py` fails when a test is left out again. Two had been failing: one described raid prep
  before PR 411 (test corrected); the other was right, the weekly Short had lost its money tip (the flip scorecard) since
  PR 407. The tip now drops its "Best: ..." sentence before the whole story goes (`show_script.brief`; the card still
  shows the best flip). Who: Claude. Size: S. Status: merged Dec 26 (PR 451, Kevin: "Merge all six").
- [x] **G7. A market that barely moved (Dec 31).** The Dec 30 daily said "The market rose 0 percent" under a green "+0.0%". A move that
  shows as zero now "barely moved" ("est resté stable" in French), with a gold "0%", no sign and no arrow, in the daily, raid prep, both
  weeklies and both podcasts. Merged Jan 1 (PR 477, Kevin: "Yes, do 1 and 2"). Check on air: the next flat day. Tests: `media/test_flat_move.py`.

## Suggested order
Items 2, 3 and 6 first (small and clearly wrong today), then 1, 4, 8 and 10 together as one sample for Kevin, then 7 so everything
after that is measured. Items 8 to 10 cost no extra render time and should change how alive the show feels the most.

## Briefs for ChatGPT and Gemini
Kevin can paste these as they are. Their work comes back as files or text; Claude reviews it and opens the pull request.
They should not edit code, workflows or publishing settings.

### Brief A: key poses and close-ups (ChatGPT, images)
> You are helping on GoldCandle, a short news show about World of Warcraft Forever auction prices, hosted by four original goblins.
> I am attaching current stills. Draw one pose sheet per goblin, plain dark navy background, same character, same clothes, same proportions:
> Grix (purple suit, round gold glasses) flipping a gold coin: ready, coin in the air, catch. Zip (blue jacket, orange hair) bouncing on his toes: down, up, landing.
> Mags (crimson suit, he/him) thumping the desk with a fist: raised, hit, settle. Fenwick (old, bald, teal suit, monocle) adjusting his monocle: reach, adjust, satisfied look.
> Then one head close-up each, showing believable goblin skin, with pores, wrinkles and warm lantern light. Original characters only: no Blizzard logos, armour or named characters. No text in the images.

Attach: one clear still of each goblin from a recent show. Used by items 12 and 17.

### Brief B: layout ideas (ChatGPT, images)
> Design three 1080x1920 layouts for a vertical goblin market news show. Each shows a goblin presenter from the waist up beside a price chart card, pointing at it.
> Keep all text between 230 and 1450 px from the top and between 64 and 880 px from the left; phone apps cover the rest. Nothing may cover the goblin's eyes or mouth.
> The bottom 530 px has no text, but should feel alive: a lit wooden desk, coins, lantern glow, small machines. Navy, gold, dark wood and copper. Use the placeholder words ITEM NAME and 00% only.

Attach: one chart frame and one team frame from a recent show. Used by items 13 and 16.

### Brief C: lines for the goblins (Gemini or ChatGPT, text)
> Write short spoken lines for four goblin news anchors. Grix: smug, warm, money-wise host. Zip: young, fast, excited. Mags: calm raid leader, he/him. Fenwick: ancient, dry wit.
> For each goblin write 12 openings, 12 replies when Grix hands over to him, 12 reactions to a price going up, 12 to a price going down and 12 goodbyes. For Grix, write 12 handovers to each of the others instead of replies.
> Each line is at most 9 words, easy to say aloud, and clear to a WoW player who has never traded. Never include a number, a price, a reason why something moved, a prediction, or advice to buy or sell. No Blizzard character names or quotes. Return a table: goblin, type, line.

Used by item 18.

### Brief D: watch like a viewer (Gemini, video)
> Watch this Short as a WoW player scrolling on a phone. List, with times: the moment you would swipe away and why; anything you could not read or understand; any moment a character looks stiff, lifeless or strange;
> anything covering a face; and the three changes that would most make you keep watching. Be blunt. Say "not sure" rather than guess, and do not judge whether the prices are right.

Attach: the MP4 or the YouTube link. Compare its notes with the table above before adding items: an AI reviewer can describe things that are not there.

## Waiting on Kevin
- Pick for Grix's glasses arms (P24 b), and his OK of the first three player news videos (G2).
- After January 3: which ending stays (G3).
- Spotify for both podcasts: his account and terms (N5, N7).
- The five questions for Grix in the app (item 29), when that update starts.

## Sources
- YouTube monetization rules, "Generic or Repetitive Content": https://support.google.com/youtube/answer/1311392?hl=en . The same page bars AI hosts posing as human experts who give financial guidance. Game gold is not that, but keep the "AI anchors & AI voices" label and keep advice out of the script.
- YouTube Analytics metrics: https://developers.google.com/youtube/analytics/metrics
- Gaze while speaking and listening (SIGGRAPH): https://dgp.toronto.edu/projects/s3-conversational-gaze/S3_Gaze_Animation/paper_pdf.pdf (found by search, not read in full)
- Practical-RIFE: https://github.com/hzwer/Practical-RIFE ; Audio2Face-3D SDK: https://github.com/NVIDIA/Audio2Face-3D-SDK
- Phase 10, safe zone working margins (top about 15%, sides 10 to 15%, bottom 25 to 35%; a guide, not platform specs): https://reap.video/blog/short-form-video-safe-zones
- Phase 10, caption styles (word highlight, 5 to 8 words a line, avoid the bottom 20%, strong contrast; a vendor blog whose figures are unsourced): https://www.opus.pro/blog/best-caption-presets-styles-boost-retention
- Advice on ideal Shorts length and "percent viewed" targets comes from creator blogs that disagree with each other, so no target from them is used here.
