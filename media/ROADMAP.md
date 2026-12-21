# GoldCandle video roadmap

Written 2026-12-20 by Claude. Kevin asked for a review of the animations and the whole video project, with everything worth
improving in one list that can be worked through slowly, some of it with ChatGPT or Gemini. Read `media/AI_HANDOFF.md`
first: its hard rules apply to every item here (verified numbers only, original goblin art, free tools, plain words for WoW players).

**How to use this file:** take the top open item, put your name and the date in its Status, work on your own branch, and tick it
off in the same pull request. One item per pull request. Any change to how a public show looks or sounds needs a sample that
Kevin has approved before it merges, because merging to `main` reaches the next public show.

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
Size: **S** under half a day, **M** about a day, **L** several days, as rough guesses. Render cost is per show.

### Phase 1: quick wins, no extra rendering
- [ ] **1. Open on the news.** Grix's first words are the biggest verified move ("Pristine Scale: 20 percent cheaper on Alliance"), with the figure on screen in the first second. Name and team come after it, in one short line. Who: Claude. Size: M. Done when: the first story figure is spoken and shown within 2 s in every show kind. Status: built Dec 20 (Claude), waiting for Kevin's OK on a sample
- [ ] **2. Keep graphics off faces.** Shrink the opening name card to a small corner bug; move the Google Play card to the lower third beside Grix; place captions by where the head is (`head_uv` is already saved per camera). Who: Claude. Size: S. Done when: a test fails if a card or caption overlaps the speaker's eyes or mouth. Status: built Dec 20 (Claude), waiting for Kevin's OK on a sample
- [ ] **3. Keep the coin in frame.** Fit the `flip` pose to the camera that airs, or start it after the cut to Grix alone. Who: Claude. Size: S. Done when: hand and coin stay inside the frame for the whole flip. Status: built Dec 20 (Claude), waiting for Kevin's OK on a sample
- [ ] **4. Charts that keep moving.** After the reveal, light up each part as it is spoken: first price, second price, then the difference. Word times are already in `timeline.json`. Who: Claude. Size: M. Done when: no card is still for more than 3 s. Status: built Dec 20 (Claude), waiting for Kevin's OK on a sample
- [ ] **5. Shorter faction and weekly shows.** Cut the weakest story rather than speed up. Who: Claude, Kevin picks the length. Size: S. Done when: Kevin has chosen between a 45 s and a 65 s version. Status: open. Also saves render time.
- [ ] **6. Matching dates.** The faction show's YouTube title said Dec 20 while the video said DEC 19 (data from 6 PM Eastern). Use the data date in both. Who: Claude. Size: S. Status: built Dec 20 (Claude), waiting for Kevin's OK on a sample
- [ ] **7. Results log.** A daily job that saves views, average percentage watched and engaged views per Short, so later choices rest on numbers. `averageViewPercentage` and `engagedViews` exist in the [YouTube Analytics API](https://developers.google.com/youtube/analytics/metrics); "viewed or swiped away" is not listed there, so Kevin would read that in YouTube Studio. Needs one more YouTube permission from Kevin. Who: Claude, plus Kevin's click. Size: M. Status: open

### Phase 2: goblins that feel alive
- [ ] **8. Look at each other.** In team shots the listener looks at the speaker most of the time, with glances away; the speaker looks at the person they name, then back to the camera. Eyes move first, the head follows. Who: Claude. Size: M. Render cost: none. Done when: "Thanks, Zip" is said to Zip. Status: open
- [ ] **9. Listeners react.** Nods, a raised brow, a grin or a wince from Zip, Mags and Fenwick that follow what is being said, not just the scene's mood. Who: Claude. Size: M. Render cost: none. Status: open
- [ ] **10. Gestures on the word that matters.** The hand lands on the stressed word (a figure or an item name), with a short wind-up before it. Plan gestures only where the body is visible. Who: Claude. Size: M. Render cost: none. Status: open
- [ ] **11. Better hands for the team.** Give Mags and Fenwick the polished hands Grix already has (`hand_polish.py`); check Zip's separately (`stand_wall.py`). Who: Claude. Size: M. Status: open
- [ ] **12. A signature habit each.** Grix flips his coin, Zip bounces on his toes, Mags thumps the desk, Fenwick adjusts his monocle. At most one per show. Who: Claude animates; ChatGPT draws the key poses (brief A). Size: L. Status: open
- [ ] **13. Goblins beside the charts.** A layout with the goblin waist-up next to the card, pointing at the part being discussed, instead of the small circle. Who: Claude; ChatGPT can mock up layouts (brief B). Size: L. Render cost: higher, because those frames go back to full size. Try it on one story per show first. Status: open
- [ ] **14. Camera life.** Slow push-ins on big figures and a slight drift in team shots. Who: Claude. Size: S as a 2D move, M in 3D. Status: open

### Phase 3: look and sound
- [ ] **15. Smoother movement.** Test making the in-between pictures with [RIFE](https://github.com/hzwer/Practical-RIFE) (free, MIT licence) instead of showing each twice. Risks: smeared fingers and lips; speed on GitHub's runners or the GTX 1060 is unknown. Who: Claude. Size: M. Done when: Kevin has compared 10 s both ways. Status: open
- [ ] **16. Use the empty bottom.** Light the desk front and add quiet, text-free life there: coins, candle glow, a tool in use. Who: ChatGPT for ideas (brief B), Claude builds. Size: M. Status: open
- [ ] **17. Skin, cloth and light.** Zip's face is washed out by the wall screens in wide shots; suits are stiff; skin is smooth up close. Who: Claude; ChatGPT paints reference close-ups (brief A). Size: L. Status: open
- [ ] **18. More varied talk.** At least 12 openings, tosses, reactions and sign-offs per goblin, so shows stop repeating. No numbers, prices, causes or advice in them. Who: Gemini or ChatGPT writes (brief C), Claude checks and adds tests. Size: S. Status: open
- [ ] **19. More lively voices.** Excitement on big moves, a pause before the figure, small goblin sounds between lines. Timing must stay exact for the lips. Who: Claude. Size: M. Status: open
- [ ] **20. Better lip movement.** Compare today's Rhubarb with NVIDIA's free [Audio2Face-3D](https://github.com/NVIDIA/Audio2Face-3D-SDK) on one sentence. Its code is MIT, its models have their own licence to read first. It asks for an NVIDIA card with CUDA 12.8 and 4 GB of memory; GitHub's free runners have no such card, so it could only run on Kevin's PC. Who: Claude. Size: L. Status: research only
- [ ] **21. Thumbnails on every path.** The tap-to-post and catch-up paths set no picture yet. YouTube also refuses pictures until Kevin verifies the channel's phone number. Who: Claude, plus Kevin's click. Size: S. Status: open

### Phase 4: growth and speed
- [ ] **22. One test at a time.** Change one thing (opening, length, title) for a week and compare in the results log. Needs item 7. Who: Claude reports, Kevin decides. Size: S each. Status: open
- [ ] **23. Lean into what gets watched.** If Blizzard news keeps leading after about 10 more Shorts, give Fenwick's news more slots. Who: Kevin decides. Status: waiting for data
- [ ] **24. Captions file on YouTube.** Upload the spoken text with each Short, for accessibility and search. The live show does not write a captions file yet. Who: Claude. Size: S. Status: open
- [ ] **25. Other realm types** for the faction show: Normal, RP and RP-PvP. Each is another full render. Who: Claude. Size: M. Status: open. Dec 21: the daily gained an ALL RULESETS card (one item on all four US rulesets, `media/rulesets.py`), which covers the other rulesets with no extra render.
- [ ] **26. Faster renders.** First measure the half-size chart frames on GitHub (merged Dec 20). Then render the still room once and only the goblins per frame, if shadows and lantern light still match. Who: Claude. Size: L. Status: waiting for the first measured show
- [ ] **27. Render machine.** Before Kevin buys used PCs, time `render_bench.py` on a candidate graphics card, so the choice rests on seconds per frame. Who: Kevin and Claude. Status: open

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
- Verify the GoldCandle YouTube channel's phone number, so thumbnails work (item 21).
- Say yes to the extra YouTube permission for the results log (item 7).
- Pick the faction show length once both versions exist (item 5).

## Sources
- YouTube monetization rules, "Generic or Repetitive Content": https://support.google.com/youtube/answer/1311392?hl=en . The same page bars AI hosts posing as human experts who give financial guidance. Game gold is not that, but keep the "AI anchors & AI voices" label and keep advice out of the script.
- YouTube Analytics metrics: https://developers.google.com/youtube/analytics/metrics
- Gaze while speaking and listening (SIGGRAPH): https://dgp.toronto.edu/projects/s3-conversational-gaze/S3_Gaze_Animation/paper_pdf.pdf (found by search, not read in full)
- Practical-RIFE: https://github.com/hzwer/Practical-RIFE ; Audio2Face-3D SDK: https://github.com/NVIDIA/Audio2Face-3D-SDK
- Advice on ideal Shorts length and "percent viewed" targets comes from creator blogs that disagree with each other, so no target from them is used here.
