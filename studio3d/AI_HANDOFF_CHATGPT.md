# 3D development coordination — 2026-12-17

## Shared base / ownership
- Latest observed main: 0a89656758580a08ab5f775adb66f7fd66ed245c.
  Claude merged #129 broadcast-v2 and #130 hourly alert checks with guarded publishing.
- Draft #128's observed head: 01effdbc772721e6a917797bf5b8080b9173d92e.
  Comparing both directions shows zero overlapping paths between main's changes
  and the draft's studio3d/ changes.
- ChatGPT art branch `chatgpt/grix-art-v3` derives from the #128 head.
  Only new files under studio3d/ are changed. Claude owns the live media/ renderer,
  media workflows, and production publishing work. No direct agent-to-agent channel
  was available; use this file and the #128 conversation to coordinate.
- Don't rewrite or force push either branch. Keep presenter-free broadcast-v2
  default, and keep publishing disabled unless owner gives explicit approval.
- Canonical host: Grix GoldCandle (Kevin's explicit selection), not Goldwick.
  Do not change existing production defaults as part of the 3D proof of concept.

## Verified progress
- On Kevin's online PC, the previous private 103-frame motion test completed:
  LOCALAPPDATA/GoldCandleStudio/private-pilot-v2/grix-private-preview.mp4
  (286,672 bytes, SHA-256 c1d1e6b385fcfb902803e743511603f8b3232137dfa1ea9901860bf32029c4ee).
  All 103 PNG frames exist. ffprobe is not on PATH there; playback/audio quality has
  not been independently verified. This is temporary System.Speech testing, NOT
  a commercially cleared publication voice.
- `stylize_grix.py` applies an ear silhouette sculpt offset to the original MPFB
  rig's 626 ear vertices across 98 existing shape keys, retaining the lip-sync
  animation; modest resting expression and darkened/desaturated suit/hair;
  background logo and slightly wider framing.
- Executed on Blender 4.5.12 LTS on Kevin's PC: actual private 360x640 render
  produced in 5.23s (64 samples), inspected visually. Ears and branding are visible.
  Still not broadcast quality: green-human facial proportions, overly wide ears,
  T-pose shoulders, generic suit and insufficient studio design. No claim of
  production-ready character or full-quality animation.
- Outputs are new, separate files in LOCALAPPDATA/GoldCandleStudio/chatgpt-art-v3/
  (grix-studio-v3.blend and .png); the v2 rig and Claude's files were not overwritten.

## Next handoff
1. Continue art direction in the separate 3D branch, using proper upper-body skeletal
   rig and seated pose, better goblin facial sculpt, natural brow/eye movement,
   professional dark tailored outfit and a distinctive newsroom. Keep original IP.
2. Test motion using a commercially cleared Piper Joe voice consistent with Claude's
   active production voice (verify exact voice license). Use real episode narration
   and source data; no invented prices or causes. Output is review-only.
3. Once visual approval is received: establish a separate integration PR against
   latest main using broadcast-v2 charts, captions, sound and data validation.
   Prefer a pre-rendered transparent/isolated anchor shot asset, not a rewrite of
   Claude's renderer. Agree file ownership and integration contract first.
4. Re-check overlap and current branch SHAs before every write/merge;
   never publish 3D preview or merge it without user quality approval.

### V4 body rig checkpoint
- Read current main media/AI_HANDOFF.md and media/README.md first; no "who's working
  on what" section was present on the published main or two known media branches.
  Added the requested coordination-only section in PR #133 (main direct push
  rejected; normal PR used instead). Blender work only, no production edits.
- `pose_grix.py` uses MPFB's default built-in skeleton and original CC0 MHCLO
  mapping for all four fitted assets (eyes 1,064, hair 2,984, teeth 3,868, suit
  9,980 vertices). The actual rig has 163 bones and retains all 98 face keys.
  Arms were posed down and forearms toward the desk, not a fabricated 2D image.
- Tested on Kevin's Blender 4.5.12: success, 360x640 still rendered in 2.73s
  at 64 samples. Saved only new files in
  LOCALAPPDATA/GoldCandleStudio/chatgpt-pose-v4/grix-newsdesk-v4.blend/.png.
  Visually inspected: relaxed shoulders rather than T-pose, but clothing seams
  still show at shoulders, desk not sufficiently visible, green-human facial
  proportions and art direction require improvement. No publication approval.
- Next: preserve-volume armature settings, desk framing, head/brow movement,
  actual V4 motion and licensed voice review.

### V5 motion and framing checkpoint
- `newsroom_motion.py` enables preserve-volume deformation on the weighted meshes,
  applies 8 restrained quaternion head-motion keyframes, preserves 38 actual
  Rhubarb speech cues across 205 frames, moves the desk into shot and widens
  the camera. Actual 360x640 render completed in 2.75s at 64 samples, inspected.
  The desk and hands are visible; wardrobe shoulder seams, brow/eyes, hair and
  original goblin character quality still need art cleanup. Not production-ready.
- Saved new files in LOCALAPPDATA/GoldCandleStudio/chatgpt-motion-v5/.
  A private 103-frame motion preview with the existing test WAV was launched
  in chatgpt-motion-v5-preview; check completion before claiming success.
  No public release or changes to media/ renderers/workflows.
