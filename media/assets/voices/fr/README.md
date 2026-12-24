# Grix's French voice (Semaine en Or)

`grix.mp3` is Grix's locked French voice: Qwen3-TTS 1.7B Base clones it for every French line (media/qwen_voice.py),
saying `voices.FR_REF_LINE`. Delete it and the French weekly goes back to the Kokoro French blend.

Kevin's pick, Dec 23 ("4, dock boss"): G, "Contremaître de Baie-du-Butin". How it was made, all free:
1. A Quebec French accent: a Common Voice 17.0 French clip (CC0) by a volunteer who gave "Français du Canada" as his accent
   (media/quebec_refs.py; fixie-ai/common_voice_17_0, common_voice_fr_23957359), cloned by Qwen3-TTS Base (Apache-2.0).
2. A goblin's voice colour: OpenVoice V2's tone colour converter (MIT) toward the round-2 VoiceDesign goblin G
   (media/goblin_fr.py, tau 0.3), with Mags's light tone touch.
Grix keeps his English name in the French show (Kevin, Dec 23).
