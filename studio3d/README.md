# GoldCandle News Network — 3D R&D (private)
**Do not enable this renderer in production**. Keep the existing classic, anchor-free
media pipeline running daily until the user approves a polished 3D pilot.

Grix GoldCandle is the sole lead anchor initially; subsequent original presenters
use the GoldCandle surname. All news, titles, narration and subtitles are English.
Keep data provenance, realm, comparison period and snapshot timestamp visible.
No invented charts, profits or predictions; no extracted game assets.

## Current work
- Original 3D scene generator creates independent studio geometry, architectural
  lighting, desk, cameras and simplified modular goblin. The mesh is still a
  placeholder, **not** a broadcast-quality sculpt. A real facial deformation rig,
  blinking, eye contact, natural body gestures, costume details, and better
  materials remain necessary.
- `animate_speech.py` maps Rhubarb cues to test mouth controls and smooth transitions;
  synthetic fixture tests are not proof of genuine synchronized speech.
- `pilot.py` orchestrates an actual private intro from a validated episode,
  recognition, scene rendering, audio mux, format checks and SHA256.
  No publishing or automatic switching. It must be exercised with real audio
  and Rhubarb installed; do not claim a pass from a mock fixture.
- The connected Windows device reported GTX 1060 6GB, not RTX 3060. Portable Blender 4.5.12 LTS and Rhubarb 1.13.0 are installed (verified version output). MPFB 2.0.18 is enabled in an isolated Blender user directory. An actual 6.83-second private English System.Speech test produced 38 Rhubarb mouth cues; the test voice is not cleared for production. Prefer Eevee
  where supported, benchmark before exporting full clips; fallback CPU Cycles
  for tests. Use only free open tools, original models and commercially cleared
  voice weights. Never download from unofficial sources.

## Improved facial rig route
MPFB is installed on the connected PC. Its official core assets are CC0.
Verified download and safe extraction on the PC of official CC0 packs: visemes02, faceunits01, makehuman_system_assets_cc0, suits01_cc0. Sources: https://static.makehumancommunity.org/assets/assetpacks.html and https://static.makehumancommunity.org/assets/assetpacks/visemes02.html.
The MPFB model generator and blendshape animation scripts are `create_grix_mpfb.py` and `animate_mpfb.py`. The first build loaded all 12 selected goblin morphs, suit, eyes, teeth and short hair, and all 15 Meta mouth shapes; facial unit name detection initially failed and was corrected. The corrected build saved a fully clothed deformable face base and animated all 38 genuine Rhubarb timing cues across 205 frames, with all 15 Meta visemes and 52 ARKit-style expression shapes present. The model has not yet passed a visual or audio quality review. Use portrait_mpfb.py for private camera/lighting tests. The files reside under the connected PC LOCALAPPDATA/GoldCandleStudio/grix-model. The real test audio and cue JSON reside under speech-test; the System.Speech audio was only a test. Verify the rendering benchmark and camera framing, then use a commercially cleared neural voice for the actual pilot before approval. The MPFB installed service
API exposes `HumanService.create_human`, `TargetService.load_target` and
`FaceService.load_targets` for genuine facial blendshapes. Use custom pointed
ear targets, longer nose, cheekbones, and green material to create an original
goblin; don't reproduce proprietary game assets. Map actual Rhubarb cues to
Meta viseme shape keys (sil, PP, DD, E, aa, O, U, FF, TH), add blinks using face
units. Validate exact target names and blendshape deformation instead of
assuming the asset downloads succeeded. Fit an original/formal CC0 suit.
A genuine model with facial topology is preferred to the current separated
primitive mouth shapes. The first preview has text partly behind the head:
move headline to a separate unobstructed graphic section/cutaway before approval.

## Local setup and execution
Python 3, FFmpeg (including ffprobe), Blender 4.3+ or 4.5 LTS, and Rhubarb Lip Sync
are required. Use official releases. On supported Windows GPU use the official
portable Blender and Rhubarb executables. Set PATH or pass explicit paths.
`blender -b --factory-startup --python build_studio.py -- --out preview --cpu`
creates a reproducible scene and still. Pass an actual validated episode with
`--episode /path/to/episode.json` to show verified headline, not dummy data.
`blender -b preview/goldcandle-studio-alpha.blend --python animate_speech.py -- --cues test-cues.json --out cue-test.blend --cpu`
exercises the mouth controls with a labeled synthetic test.
`python pilot.py --episode ../media-output/episode.json --out pilot-001 --blender /path/to/blender --rhubarb /path/to/rhubarb`
renders a private narrated intro. Provide a cleared voice WAV matching the intro
script or use the existing producer's Piper/Flite speech. No paid service.
Use unique output directories. At full quality use 1080x1920, 30fps; smaller tests
are never publication assets.

## Approve production only after these acceptance gates
1. Art: professional original goblin sculpt, joined and deformable face, consistent
   silhouette and costume, natural teeth/eyes, non-plastic shader. Compare private
   render against the original goblin concept; reject the simplistic placeholder.
2. Performance: genuine English speech-cue lipsync validated on real narration;
   no facial seams, jitter, popping, clipping or excessive motion; believable
   blinks and natural gestures. Listen and inspect frame-by-frame and at 1x.
3. Editorial: real validated episode data integrated into broadcast. Open on an
   actionable headline; cut to full-screen charts for evidence; no claim of
   guaranteed profits. Clear realm, date, comparison basis, source, disclosure.
4. Broadcast: original opening sting, camera changes, stable lower thirds, tickers
   only when supported by data, readable vertical safe-area captions and end CTA.
   No stock copyrighted music or copied television brand assets.
5. Technical: 1080x1920 30fps H.264/AAC, clear peak-safe voice, captions and duration
   matched, no dead air, no invented numbers, artifact checksum; repeated tests of
   daily/weekly/raid/alerts; GPU benchmark and fallback if PC offline.
6. Product: verified actual Google Play CTA, publication metadata, review preview,
   app install/click metrics where available, no paid editing. Show exact content
   and obtain user's posting approval. Only switch from classic after user
   approves the quality and the production PR passes CI.
7. Operate: no duplicate posts, no stale price alerts, stable queue and dashboard
   states, retain previous published status and avoid other scheduled campaigns.
   If 3D worker unavailable, continue classic videos; never block the news desk.

Success is a consistently trustworthy and attractive broadcast; audience ranking
and downloads are goals, not claims or guarantees.

### Portrait and private motion preview checkpoint (Dec 17)
The initial real 540x960 EEVEE portrait rendered on the connected GTX 1060,
but was visibly overexposed and the T-pose looked unsuitable. The second
pass, `refine_portrait.py`, produced a 360x640 render in 4.38 seconds
after startup at 64 samples, with all five textures packed. Skin color and
lighting are substantially improved, but the character still reads as a
green human with small pointed ears; the suit and backdrop need art direction,
and the shoulder pose needs rigging. Neither portrait is approved.
`render_mpfb_preview.py` renders actual cue-driven frames at 15 or 30 fps
and uses Blender's own video sequencer to mux WAV narration into H.264/AAC.
An independent three-frame local smoke test verified both streams via ffprobe.
The full private 6.83-second preview was initiated on the PC in
LOCALAPPDATA/GoldCandleStudio/private-pilot-v2; inspect its process/output
before calling it successful. Do not publish this temporary technical voice.
Next: original goblin silhouette and ears, more expressive brows and eyes,
deliberate dark tailored wardrobe, seated pose/upper-body rig, properly
branded graphics and a cleared voice; inspect mouth movement at actual speed.

### Claude checkpoint (Dec 17, branch `studio3d-continue`, built on this branch)
Kevin asked Claude to continue this work, not replace it. Everything above still applies; these
are the steps from the "Next:" line, done on GitHub's free Linux runners so the PC is optional.

- **Runs without the PC.** `.github/workflows/goldcandle-studio3d.yml` downloads the same official
  free tools (`ci/fetch_tools.py`: Blender 4.5 LTS with sha256 check, MPFB 2.0.18 from
  extensions.blender.org, MakeHuman CC0 packs, Rhubarb 1.13), installs MPFB (`ci/install_mpfb.py`)
  and runs `create_grix_mpfb.py` unchanged in spirit. Look-dev stills go to the `studio3d-previews`
  branch (`runs/<n>/`), since artifacts are not visible to every reviewer.
- **Goblin silhouette** (`grix_goblin.py`, called from `create_grix_mpfb.py` before clothes so MPFB
  fits them): one extra shape key from the CC0 ear and nose targets' own vertex masks: long ears
  that sweep out and back from the skull, longer nose, then an edge-smoothing pass. Bigger eyes and
  wider mouth via the existing targets. MPFB default rig; arms lowered onto the desk; head x1.14 on
  narrower shoulders. Look: procedural olive skin (no textures), amber eyes, dark hair, the suit
  atlas recoloured to charcoal with a gold tie.
- **Newsroom** (`build_studio.py --keep-host`, then `newsroom_grix.py`): ChatGPT's set is built
  around the MPFB Grix instead of the primitive host; Grix is scaled x2 and placed with his hands
  on the counter; the three cameras are aimed at his real head (CAM_01 wide, CAM_02 close, new
  CAM_03 three-quarter); gold coin stacks, a lit gold candle, brass cogs, lantern light.
- **Whole episodes** (`.github/workflows/goldcandle-studio3d-episode.yml`, manual or on push):
  verified episode from data.kcaron.top (`media/produce.py --plan-only`), Piper joe narration
  with the production license guard, `episode3d.py plan` (same timing rules as broadcast_v2),
  Rhubarb on the whole voice track, `perform_grix.py` (ChatGPT's viseme mapping plus jaw, seeded
  blinks, brow lifts per story, smile on the sign-off, head sway and nods, camera cuts), six
  parallel `render_shard.py` jobs (Cycles CPU, 720x1280, 15 fps), then `episode3d.py compose`
  (broadcast_v2 header, ticker, word captions, music bed, -14 LUFS; anchor headline shot with a
  TOP STORY / BREAKING strap, full-screen chart cards with Grix in a gold bubble, Google Play
  sign-off on the three-quarter camera). The MP4 and stills go to the `studio3d-episodes` branch.
- **Still open against the gates:** face still reads partly human (gate 1); review lip sync at 1x
  and frame by frame (gate 2); hands are open and static; no opening sting yet (gate 4); Kevin's
  approval of quality and posting (gate 6). Production stays on broadcast-v2 until Kevin approves.

## Schedule and publishing (Dec 17 evening)
- ChatGPT's art is final (#135, #136 merged; ChatGPT froze it). Episodes now render with that Grix.
- `goldcandle-studio3d-episode.yml` runs on main at minute 17 every hour with the 2D show's calendar (daily,
  Tuesday weekly after the reset, Tue/Fri raid, alerts). Output: artifact `goldcandle-3d-<kind>-<key>` and `latest/<kind>/` on
  branch `studio3d-episodes`.
- Kevin chose one click per episode: the `publish` job waits for his Approve, then uploads YouTube private and
  TikTok private. Setup: `media/PUBLISHING_SETUP.md`.
- Known gaps for later polish: the mouth opens modestly (mostly a speaking smile), the face still reads partly
  human, hands rest without gestures.

## Trading floor set (Dec 18, Kevin: "Bloomberg or stock trading news room inside WoW")
`newsroom_trading_floor.py` replaces the warm market dressing by default (`GOLDCANDLE_SET=market` brings it back).
Blue-black LED monitor wall behind the anchor (lead chart, side tiles, movers board, brand tile), two amber
scrolling tickers, riveted brass frame, copper pipes with gauges, brass cogs, goblin pendant lamps, black
lacquer desk top with gold edge and amber light line, two desk monitors outside the anchor's arms.
ChatGPT's counter footprint and height are unchanged, so Grix's hands rest where they always did.
Data rule kept: every chart, price and ticker line comes from the episode JSON (`build_studio.py` stores it in
`scene['goldcandle_episode']`); look-dev runs without an episode use `fixtures/sample-episode.json`, the real
Dec 17 raid episode from data.kcaron.top, so even previews show real numbers with their own date.

### Painted, in-game look (Dec 18 rework)
Kevin's feedback on the first trading floor: too CG, side monitors at odd angles, no textures. Now:
- `painted_textures.py` draws hand-painted style textures in Blender's own Python with fixed seeds (wood planks,
  riveted iron plates, worn brass, flagstones, CRT screen glass). They are original, free, need no download and
  are packed into the .blend.
- The set's walls are painted dark wood, the desk front is riveted iron, the desk top is painted wood, trims and
  cogs are painted brass, the floor is flagstones, and monitors sit in chunky iron housings with brass bolts.
  Materials are mostly matte, like WoW, and are swapped per set object so nothing Grix shares changes.
- Desk monitors and side towers now face the camera square.

## News team (Dec 18)

Each episode kind has its own goblin anchor, built with Grix's pipeline (`news_team.py`, `create_anchor_mpfb.py`,
`anchor_shape.py`, `anchor_style.py`): Grix for daily and weekly, Zip for price alerts, Mags for raid prep and
Fenwick for Blizzard news. `ci/build_newsroom.sh` reads the kind from `episode.json` (`news_team.py for <episode>`)
and builds that anchor into the same `grix-newsroom.blend`, so performance, rendering and compose are unchanged.
`GC_ANCHOR=<id>` forces one anchor. Preview stills: `goldcandle-studio3d-team.yml`.

## GoldCandle Live: the feels-live show (Dec 18)

Kevin picked a "feels-live" news show: rendered, free, posted only with his tap, not a real livestream. Grix hosts
the whole show and throws to Zip (alerts), Fenwick (Blizzard news) and Mags (raid prep).

* `show_script.py`: who says what. Stories are the desks' verified scene lines; banter is names, handoffs and
  reactions (direction from the data's own tone and percentage). `python studio3d/test_show_script.py`.
* `show3d.py plan`: voices per line (Kokoro anchors), timing, master mix, and one plan folder per anchor
  (`anchors/<id>/`: its own voice track for Rhubarb, a timeline where other anchors' lines are "listen" beats,
  cams.json, and ranges.json = the 15 fps frames where it is on screen).
* Per anchor: `ci/build_newsroom.sh` with `GC_ANCHOR`, Rhubarb, `perform_grix.py`, then `show_cameras.py` (cuts and
  head positions per camera), then `render_ranges.py` (only the listed frames).
* `show3d.py compose`: quad, two-shot, single with strap, full-screen chart, ON AIR bug, breaking bar, wipes.
  `--stills DIR` (one picture per anchor) makes a quick animatic without Blender.
* Length: aims for about 75 s, refuses anything over 90 s.
* Shared newsroom (Kevin's yes, Dec 18): `show_stage.py` puts every anchor in Grix's room (Grix centre desk, Fenwick
  beside him, Mags at the end, Zip standing at the screen wall) with one camera plan; every frame renders once.
* Review runs: `goldcandle-studio3d-show.yml` by hand, or a push to `claude/goldcandle-live-show` (19.5 s sample).
  They make one show with every desk and never post.
* Posting format: with the repository variable `GOLDCANDLE_FORMAT=live`, the same workflow's scheduled runs make
  the daily, weekly, raid and news episodes as one-desk live shows (`show_pick.py`: same calendar, the
  `GOLDCANDLE_EPISODES_PAUSED` file, one show per run, artifact `goldcandle-live-<kind>-<key>`). Grix opens, tosses
  to that desk and signs off; a daily show is Grix alone. Posting follows the usual `GOLDCANDLE_PUBLISH` and
  `GOLDCANDLE_YT_MODE=tap` rules, and `goldcandle-studio3d-episode.yml` then makes only breaking alerts.
  Without the variable nothing changes.
