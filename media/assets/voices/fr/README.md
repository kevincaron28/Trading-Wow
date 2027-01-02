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

# Zip's and Fenwick's French voices (samples, January 2, 2027; Kevin picks)

No show uses these yet: there is no `zip.mp3` or `fenwick.mp3` here. `media/fr_crew.py` makes them as Mags's was made: a clone
(Qwen3-TTS Base, Apache-2.0) of a Quebec volunteer in Common Voice 17.0 French (fixie-ai/common_voice_17_0, CC0, accent given as
"Français du Canada"), then a goblin's voice colour (OpenVoice V2, MIT). Every volunteer is anonymous; nobody known is cloned.

| Option | Accent: volunteer, clips (CC0) | Goblin colour | Strength (tau) | Middle pitch |
|---|---|---|---|---|
| Zip A, "Jeune gouailleur" | Y1, a man in his twenties: common_voice_fr_27502323, 27502324, 27502326 | round-2 VoiceDesign goblin F | 0.1 | 172 Hz |
| Zip B, "Zip lui-même" | F: common_voice_fr_20009027 | his own English voice (Kokoro blend, Apache-2.0) | 0.3 | 128 Hz |
| Zip C, "Apprenti bricoleur" | E: common_voice_fr_27421563 | "Tinker apprentice" VoiceDesign goblin | 0.3 | 314 Hz |
| Fenwick A, "Doyen du registre" | O2, a man in his seventies: common_voice_fr_24727718 | his own English voice (VoiceDesign) | 0.1 | 84 Hz |
| Fenwick B, "Vieux savant" | O1, a man in his seventies: common_voice_fr_19148223, 19148313 | "Old scholar" Kokoro blend | 0.1 | 147 Hz |
| Fenwick C, "Archiviste" | O2, as Fenwick A | "Dusty archivist" Kokoro blend | 0.1 | 112 Hz |

Grix is at 140 Hz and Mags at 102. Zip's reference clips are read 8% faster, Fenwick's 4% slower. The samples, the reference
clips and the reports are on the voice-previews branch, `cohost-fr-crew/`. To use a pick, copy its reference clip
(`cohost-fr-crew/refs/`: ZIP-4, ZIP-1, ZIP-2, FEN-5, FEN-3, FEN-4) here as `zip.mp3` or `fenwick.mp3`, and add `zip` to
`voices.QWEN_ANCHORS` (`qwen_available` also wants an English clip of that name: give it a French-only way through).
