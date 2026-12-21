"""GoldCandle 3D broadcast: plan and compose an episode around the MPFB Grix (private R&D).

Continues ChatGPT's studio3d pilot (pilot.py: verified episode -> narration -> Rhubarb -> Blender
-> frames -> mux) from a single intro line to a whole broadcast, keeping its editorial rule from
studio3d/README.md: open on the anchor with the headline, then full-screen charts, then the call to
action. Graphics, captions, ticker, music bed and loudness come from media/broadcast_v2.py so the
3D episode and the production template share one look. Production never imports this file.

  python studio3d/episode3d.py plan --episode media-plan/episode.json --out EP
      narration per scene (Piper when PIPER_VOICE is set, else Flite), the same timing rules as
      broadcast_v2, voice track for Rhubarb, mixed audio, timeline.json, dialog.txt
  python studio3d/episode3d.py compose --plan EP --frames FRAMES --out video.mp4
      30 fps 1080x1920 H.264/AAC from the 15 fps Blender frames plus broadcast graphics
"""
from __future__ import annotations
import argparse, json, math, pathlib, re, subprocess as sp, sys, wave
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

ROOT = pathlib.Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "media"))
import broadcast_v2 as v2, goblin_audio  # noqa: E402

W, H, FPS, SR = v2.W, v2.H, v2.FPS, v2.SR
ANCHOR_FPS = 15
CTA_TEXT = "Free on Google Play. Search GoldCandle."

def check_episode(ep):
    # Same guard as ChatGPT's pilot.py: only verified GoldCandle recaps for the US PvP Horde house.
    # News episodes read Blizzard's own WoW Forever forum posts (media/news.py) or, since Dec 21, a Forever announcement
    # Wowhead reported (media/wowhead.py, its www.wowhead.com/news= page); everything else is GoldCandle data.
    ok = (("https://data.kcaron.top/", "https://us.forums.blizzard.com/en/wow/t/", "https://www.wowhead.com/news=")
          if ep.get("kind") == "news" else ("https://data.kcaron.top/",))
    assert ep["source"].startswith(ok), "unverified source"
    assert ep["house"] == ("US • PVP • HORDE, ALLIANCE, BLACKWATER" if ep.get("kind") == "gap" else "US • PVP HORDE") and ep["scenes"] and all(s.get("voice") for s in ep["scenes"])

def write_wav(path, x, sr=SR):
    x = np.clip(x, -1, 1)
    with wave.open(str(path), "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes((x * 32000).astype("<i2").tobytes())

def plan(ep_path: pathlib.Path, out: pathlib.Path):
    from render import speak
    ep = json.loads(ep_path.read_text()); check_episode(ep)
    out.mkdir(parents=True, exist_ok=True); (out / "episode.json").write_text(json.dumps(ep, indent=2, ensure_ascii=False))
    seed = int.from_bytes(ep.get("key", "0").encode()[-4:].rjust(4, b"0"), "big")
    scenes = ep["scenes"] + [{"voice": ep.get("cta") or CTA_TEXT, "cta": True}]
    timeline, engines, at = [], set(), 0.0
    for i, s in enumerate(scenes):
        txt, wav = out / f"scene-{i}.txt", out / f"scene-{i}.wav"
        txt.write_text(s["voice"]); engines.add(speak(txt, wav, anchor=ep.get("anchor")))
        x = v2.read_wav(wav); a, b = v2.speech_span(x)
        lead_in = 0.0 if i == 0 else 0.2
        length = max(2.4 if not s.get("cta") else 2.6, lead_in + (b - a) + 0.45)
        # Anchor shots: the opening headline and the sign-off. Middle scenes are full-screen charts.
        shot = "anchor" if i == 0 else ("cta" if s.get("cta") else "chart")
        timeline.append(dict(index=i, shot=shot, start=at, length=length, vstart=at + lead_in, vstart_in=a, vend_in=b,
                             tone=s.get("tone", "gold"), voice=s["voice"],
                             words=[(at + lead_in + s0, at + lead_in + s1, w) for s0, s1, w in v2.word_times(s["voice"], 0, b - a)]))
        at += length
    total = at
    if total < 10: timeline[-1]["length"] += 10 - total; total = 10.0
    if total > 59: raise ValueError(f"episode too long for Shorts: {total:.1f}s")
    n = int(total * SR) + SR
    voice = np.zeros(n, np.float32); events = [("alarm", 0.05)] if ep.get("kind") == "alert" else []
    for k, sc in enumerate(timeline):
        x = v2.read_wav(out / f"scene-{k}.wav")
        v2.place(voice, x[int(sc["vstart_in"] * SR): int(sc["vend_in"] * SR)], sc["vstart"])
        if k: events.append(("turn", sc["start"] - 0.18))
        if sc["shot"] == "chart": events.append(({"up": "up", "down": "down"}.get(sc["tone"], "flat"), sc["start"] + 0.7))
    voice *= 0.9 / max(1e-6, np.abs(voice).max())
    write_wav(out / "voice.wav", voice[: int(total * SR)])
    write_wav(out / "mix.wav", goblin_audio.mix(voice, events, total, seed))
    sp.run(["ffmpeg", "-y", "-v", "error", "-i", str(out / "voice.wav"), "-ar", "16000", "-ac", "1", str(out / "voice16k.wav")], check=True)
    (out / "dialog.txt").write_text(" ".join(sc["voice"] for sc in timeline), encoding="utf-8")
    meta = dict(total=total, fps=FPS, anchor_fps=ANCHOR_FPS, voice_engine=",".join(sorted(engines)), seed=seed,
                frames_30=math.ceil(total * FPS), timeline=timeline)
    (out / "timeline.json").write_text(json.dumps(meta, indent=2, ensure_ascii=False))
    print(f"PLAN {len(timeline)} scenes, {total:.2f}s, voice {meta['voice_engine']}", flush=True)
    return meta

# ---------------------------------------------------------------- compose
STRAP_FULL = 4.2  # seconds the full strap stays up before it slims down above the ticker

def lower_third(ep, sc, t) -> Image.Image:
    """Breaking-news style strap: kind tag, headline metric, story title. Slides in over 0.35 s, holds, then
    folds into a slim one-line bar just above the ticker so the chest and hands are clear for gestures."""
    s = ep["scenes"][0]
    tag = "BREAKING" if ep.get("kind") == "alert" else "BLIZZARD NEWS" if ep.get("kind") == "news" else "TOP STORY"
    im = Image.new("RGBA", (W, 330), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    e = v2.ease(min(1, t / 0.35)); x0 = int(-W * (1 - e)) + v2.SAFE_L
    tone = v2.TONE.get(s.get("tone"), v2.GOLD)
    pill = v2.RED if ep.get("kind") == "alert" else v2.GOLD
    fold = max(0.0, min(1.0, (t - STRAP_FULL) / 0.5))  # first half: full strap out, second half: slim bar in
    right = v2.SAFE_R + x0 - v2.SAFE_L
    if fold < .5:  # full strap (fades and drops as it folds)
        a = 1 - v2.ease(fold * 2); dy = int(60 * (1 - a))
        f_tag = v2.font(34); tw = d.textlength(tag, font=f_tag)
        d.rounded_rectangle((x0, dy, x0 + tw + 44, 58 + dy), 10, fill=(*pill, int(255 * a)))
        d.text((x0 + 22, 9 + dy), tag, font=f_tag, fill=(*v2.INK, int(255 * a)))
        d.rounded_rectangle((x0, 68 + dy, right, 252), 18, fill=(*v2.INK, int(236 * a)), outline=(*tone, int(255 * a)), width=4)
        f_m = v2.fit(d, s["metric"], 80, v2.SAFE_R - x0 - 60)
        d.text((x0 + 28, 80 + dy), s["metric"], font=f_m, fill=(*tone, int(255 * a)))
        f_t = v2.fit(d, s["title"], 42, v2.SAFE_R - x0 - 60, minsize=26)
        d.text((x0 + 28, 186 + dy), s["title"], font=f_t, fill=(*v2.WHITE, int(255 * a)))
    if fold > .5:  # slim bar: tag pill + metric on one line, sitting on the ticker
        a = v2.ease(fold * 2 - 1); y0 = 186
        d.rounded_rectangle((x0, y0, right, 252), 12, fill=(*v2.INK, int(232 * a)), outline=(*tone, int(255 * a)), width=3)
        f_tag = v2.font(26); tw = d.textlength(tag, font=f_tag)
        d.rounded_rectangle((x0 + 10, y0 + 10, x0 + tw + 38, 242), 8, fill=(*pill, int(255 * a)))
        d.text((x0 + 24, y0 + 15), tag, font=f_tag, fill=(*v2.INK, int(255 * a)))
        mx = x0 + tw + 56
        f_m = v2.fit(d, s["metric"], 40, right - mx - 20, minsize=24)
        d.text((mx, y0 + 11), s["metric"], font=f_m, fill=(*tone, int(255 * a)))
    return im

# Where things sit over an anchor alone on screen (media/ROADMAP.md item 2): captions between the header and the eyes, the
# Play card in the lower third, right of the hand that flips the coin. test_faces.py holds these against the head positions.
CAPTION_TOP = 400                        # top of the caption area in singles; text is at most 152 px high from 20 px below it
PLAY_BOX = (330, 1074, v2.SAFE_R, 1322)


def play_card(t) -> Image.Image:
    """The sign-off card: where to get the app, under Grix's chin instead of over his mouth. Slides up in 0.35 s."""
    w, h = PLAY_BOX[2] - PLAY_BOX[0], PLAY_BOX[3] - PLAY_BOX[1]
    im = Image.new("RGBA", (w, h), (0, 0, 0, 0)); d = ImageDraw.Draw(im); e = v2.ease(min(1, max(0, t) / 0.35)); dy = int(60 * (1 - e))
    d.rounded_rectangle((0, dy, w - 1, h - 1), 18, fill=(*v2.INK, 240), outline=v2.GOLD, width=4)
    for i, (txt, col) in enumerate((("Know the market", v2.WHITE), ("before you trade.", v2.GOLD))):
        d.text((28, dy + 22 + i * 56), txt, font=v2.font(48, "Black"), fill=col)
    txt = "FREE ON GOOGLE PLAY"; f = v2.font(36, "Black"); pulse = int(3 * math.sin(t * 6))
    d.rounded_rectangle((24 - pulse, dy + 156 - pulse, w - 24 + pulse, dy + 222 + pulse), 14, fill=v2.GOLD)
    d.text(((w - d.textlength(txt, font=f)) / 2, dy + 167), txt, font=f, fill=v2.INK)
    if e < 1: im.putalpha(im.getchannel("A").point(lambda q: int(q * e)))
    return im


STING = 1.0  # seconds: opening ident over the wide shot

def sting(ep, now) -> Image.Image | None:
    """Opening ident (gate 4): gold rules sweep in, GOLDCANDLE + episode tag, then clear for the anchor."""
    if now >= STING: return None
    a = min(1, now / 0.18) * min(1, (STING - now) / 0.25)
    im = Image.new("RGBA", (W, 360), (0, 0, 0, 0)); d = ImageDraw.Draw(im)
    d.rectangle((0, 40, W, 320), fill=(*v2.INK, int(210 * a)))
    sweep = v2.ease(min(1, now / 0.45))
    for y in (40, 316):
        x1 = int(W * sweep) if y == 40 else W - int(W * sweep)
        d.rectangle((0, y, x1, y + 4) if y == 40 else (x1, y, W, y + 4), fill=(*v2.GOLD, int(255 * a)))
    tag = "BREAKING NEWS" if ep.get("kind") == "alert" else v2.KIND_TAG.get(ep.get("kind", "daily"), "MARKET NEWS")
    f1 = v2.font(108); f2 = v2.font(40)
    rise = int(26 * (1 - v2.ease(min(1, now / 0.35))))
    w1 = d.textlength("GOLDCANDLE", font=f1)
    d.text(((W - w1) / 2, 92 + rise), "GOLDCANDLE", font=f1, fill=(*v2.GOLD, int(255 * a)))
    w2 = d.textlength(tag, font=f2)
    col = v2.RED if ep.get("kind") == "alert" else v2.WHITE
    d.text(((W - w2) / 2, 232 + rise), tag, font=f2, fill=(*col, int(255 * a)))
    return im

def anchor_frame(frames_dir, idx, cache={}):
    files = cache.setdefault("files", sorted(pathlib.Path(frames_dir).glob("frame-*.png")))
    f = files[min(idx, len(files) - 1)]
    if cache.get("last") != f:
        cache["last"] = f; cache["img"] = Image.open(f).convert("RGB")
    return cache["img"]

def full_anchor(img: Image.Image) -> Image.Image:
    return img.resize((W, H), Image.Resampling.LANCZOS) if img.size != (W, H) else img.copy()

def pip(img: Image.Image, head_uv) -> Image.Image:
    """Circular picture-in-picture of the 3D anchor's face, gold ring, like the v2 anchor bubble."""
    side = 230; u, v = head_uv; w, h = img.size; r = int(w * 0.34)
    cx, cy = int(u * w), int((1 - v) * h)
    face = img.crop((cx - r, cy - r, cx + r, cy + r)).resize((side, side), Image.Resampling.LANCZOS)
    mask = Image.new("L", (side, side), 0); ImageDraw.Draw(mask).ellipse((0, 0, side - 1, side - 1), fill=255)
    out = Image.new("RGBA", (side + 14, side + 14), (0, 0, 0, 0)); d = ImageDraw.Draw(out)
    d.ellipse((0, 0, side + 13, side + 13), fill=v2.GOLD); out.paste(face, (7, 7), mask)
    return out

_g = Image.new("L", (1, H)); _g.putdata([int(235 * min(1, (640 - y) / 260)) if y < 640 else int(178 * min(1, (y - 1200) / 340)) if y > 1200 else 0 for y in range(H)])
SHADE = _g.resize((W, H))
SHADE_RGB = (26, 15, 8)   # lamp-lit wood brown, not near-black blue: the desk and hands stay readable behind the captions

def set_backdrop(img: Image.Image, idx, hdr, cache={}) -> Image.Image:
    """Chart scenes sit on the live newsroom shot, softened and dimmed, instead of a flat panel: the set, its warm
    light and Grix's motion stay on screen behind the card. Cached per rendered anchor frame."""
    if cache.get("idx") == idx: return cache["im"].copy()
    small = img.resize((W // 6, H // 6), Image.Resampling.BILINEAR).filter(ImageFilter.GaussianBlur(5))
    im = small.resize((W, H), Image.Resampling.BICUBIC)
    im = Image.blend(im, Image.new("RGB", (W, H), (10, 12, 18)), 0.58)
    im.paste(SHADE_RGB, (0, 0, W, H), SHADE)
    ImageDraw.Draw(im).rectangle((0, 0, W, 10), fill=v2.GOLD)
    im.paste(hdr, (0, 0), hdr)
    cache["idx"], cache["im"] = idx, im
    return im.copy()

TARGET_LUFS = -14.0

def _lufs(wav, chain):
    r = sp.run(["ffmpeg", "-hide_banner", "-nostats", "-i", str(wav), "-af", chain + ",ebur128", "-f", "null", "-"],
               capture_output=True, text=True, check=True)
    return float(re.findall(r"I:\s+(-?[0-9.]+) LUFS", r.stderr)[-1])

def loud_filter(wav):
    """Measure the mix as it will be muxed (48 kHz stereo), raise it to -14 LUFS integrated and hold peaks under
    about -1.5 dBFS with a limiter. The limiter takes back up to about 1 LU on loud voices (episodes landed at
    -14.8 to -14.9), so the chain is measured a second time after the limiter and the gap is added back."""
    pre = "aresample=48000,aformat=channel_layouts=stereo"
    lim = "alimiter=limit=0.84:attack=3:release=60:level=false"
    try:
        gain = max(-12.0, min(14.0, TARGET_LUFS - _lufs(wav, pre)))
        for _ in range(2):  # usually one correction is enough; stop once within 0.3 LU
            got = _lufs(wav, f"{pre},volume={gain:.2f}dB,{lim}")
            if abs(got - TARGET_LUFS) <= 0.3: break
            gain = max(-12.0, min(16.0, gain + TARGET_LUFS - got))
        return f"{pre},volume={gain:.2f}dB,{lim}"
    except Exception as e:  # never fail an episode over loudness; fall back to the single pass
        print("loudness measure failed, single pass:", e)
        return "aresample=48000,loudnorm=I=-14:TP=-1.5:LRA=11,aresample=48000"

def compose(plan_dir: pathlib.Path, frames: pathlib.Path, out: pathlib.Path):
    meta = json.loads((plan_dir / "timeline.json").read_text()); ep = json.loads((plan_dir / "episode.json").read_text())
    shots = json.loads((frames / "shots.json").read_text()) if (frames / "shots.json").exists() else {}
    head_uv = shots.get("pip_head_uv", [0.5, 0.58])
    timeline, total = meta["timeline"], meta["total"]
    for sc in timeline: sc["groups"] = v2.chunks(v2.display_words([tuple(w) for w in sc["words"]]))
    bg = v2.background(meta["seed"]); v2.header(bg, ep, True)
    scenes = ep["scenes"] + [{"voice": ep.get("cta") or CTA_TEXT, "cta": True}]
    statics = [v2.card_static(ep, scenes[k]) if sc["shot"] == "chart" else None for k, sc in enumerate(timeline)]
    hdr = Image.new("RGBA", (W, 420), (0, 0, 0, 0)); v2.header(hdr, ep, True)
    args = ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pixel_format", "rgb24", "-video_size", f"{W}x{H}", "-framerate", str(FPS), "-i", "-",
            "-i", str(plan_dir / "mix.wav"), "-af", loud_filter(plan_dir / "mix.wav"), "-ac", "2", "-t", f"{total:.3f}",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "19", "-pix_fmt", "yuv420p", "-threads", "2",
            "-c:a", "aac", "-b:a", "160k", "-ar", "48000", "-movflags", "+faststart", str(out)]
    proc = sp.Popen(args, stdin=sp.PIPE)
    try:
        for f in range(math.ceil(total * FPS)):
            now = f / FPS
            k = next(i for i, sc in enumerate(timeline) if now < sc["start"] + sc["length"] or i == len(timeline) - 1)
            sc = timeline[k]; t = now - sc["start"]
            a3d = anchor_frame(frames, int(now * meta["anchor_fps"]))
            if sc["shot"] == "chart":
                im = set_backdrop(a3d, int(now * meta["anchor_fps"]), hdr)
                card = v2.draw_card_dynamic(statics[k][0], statics[k][1], scenes[k], t, False)
                e = v2.ease(t / 0.32); slide = int(90 * (1 - e))
                if e < 1: card.putalpha(card.getchannel("A").point(lambda q: int(q * e)))
                im.paste(card, (v2.CARD[0] + slide, v2.CARD[1]), card)
                b = pip(a3d, head_uv); im.paste(b, (v2.SAFE_L - 6, v2.CAPTION_Y - 40), b)
            else:
                im = full_anchor(a3d)
                # darken the top and bottom so graphics read on the set
                im.paste(SHADE_RGB, (0, 0, W, H), SHADE)
                im.paste(hdr, (0, 0), hdr)
                if sc["shot"] == "anchor":
                    if now >= STING: lt = lower_third(ep, sc, now - STING); im.paste(lt, (0, 1070), lt)  # strap after the sting
                else:
                    cta = play_card(t); im.paste(cta, PLAY_BOX[:2], cta)
            st = sting(ep, now)
            if st: im.paste(st, (0, 640), st)
            im.paste(v2.ticker_strip(ep.get("ticker") or [], now), (0, v2.TICKER[1]))
            group = next((g for g in sc["groups"] if g[0][0] - 0.05 <= now < g[-1][1] + 0.25), None)
            if group and sc["shot"] == "chart": v2.caption(im, group, now, True)
            elif group:  # anchor shots: captions sit above the head, clear of the face and the strap
                ov = Image.new("RGBA", (W, H), (0, 0, 0, 0)); v2.caption(ov, group, now, False)
                ov = ov.crop((0, v2.CAPTION_Y - 20, W, v2.CAPTION_Y + 200)); im.paste(ov, (0, 432), ov)
            proc.stdin.write(im.convert("RGB").tobytes())
    finally:
        proc.stdin.close(); rc = proc.wait()
    if rc: raise sp.CalledProcessError(rc, args)
    print("COMPOSED", out, f"{total:.2f}s", flush=True)

if __name__ == "__main__":
    p = argparse.ArgumentParser(); sub = p.add_subparsers(dest="cmd", required=True)
    a1 = sub.add_parser("plan"); a1.add_argument("--episode", type=pathlib.Path, required=True); a1.add_argument("--out", type=pathlib.Path, required=True)
    a2 = sub.add_parser("compose"); a2.add_argument("--plan", type=pathlib.Path, required=True); a2.add_argument("--frames", type=pathlib.Path, required=True); a2.add_argument("--out", type=pathlib.Path, required=True)
    a = p.parse_args()
    if a.cmd == "plan": plan(a.episode, a.out)
    else: compose(a.plan, a.frames, a.out)
