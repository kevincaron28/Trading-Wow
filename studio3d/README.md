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
- The connected Windows device reported GTX 1060 6GB, not RTX 3060. Prefer Eevee
  where supported, benchmark before exporting full clips; fallback CPU Cycles
  for tests. Use only free open tools, original models and commercially cleared
  voice weights. Never download from unofficial sources.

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
