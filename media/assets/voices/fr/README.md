# Grix's French voice (Semaine en Or)

`grix.mp3` is Grix's locked French voice: Qwen3-TTS 1.7B Base clones it for every French line (media/qwen_voice.py),
saying `voices.FR_REF_LINE`. Delete it and the French weekly goes back to the Kokoro French blend.

Kevin's pick, Dec 23 ("4, dock boss"): G, "Contremaître de Baie-du-Butin". How it was made, all free:
1. A Quebec French accent: a Common Voice 17.0 French clip (CC0) by a volunteer who gave "Français du Canada" as his accent
   (media/quebec_refs.py; fixie-ai/common_voice_17_0, common_voice_fr_23957359), cloned by Qwen3-TTS Base (Apache-2.0).
2. A goblin's voice colour: OpenVoice V2's tone colour converter (MIT) toward the round-2 VoiceDesign goblin G
   (media/goblin_fr.py, tau 0.3), with Mags's light tone touch.
Grix keeps his English name in the French show (Kevin, Dec 23).

# Mags's French voice (the French podcast, Dec 24)

Kevin's pick, Dec 24 ("Voice 1"): `mags.mp3` is option MAGS-H of `media/fr_cohost.py`, a Quebec clone (Common Voice CC0 volunteer H)
in the colour of Mags's own English voice (OpenVoice V2, tau 0.1). It was the clearest of the three (3% of its words misheard) and
sits well below Grix's voice (106 Hz against 140), so the two are easy to tell apart. The others: MAGS-E, TAVERNE
(voice-previews branch, `cohost-fr/refs/`). To change it, put another option's reference clip here under the same name.
