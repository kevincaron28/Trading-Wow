"""GoldCandle Weekly podcast (media/podcast.py): every spoken figure from the recap, talk with no figures, all four anchors."""
import unittest, datetime as dt, pathlib, re
import podcast as PC
import produce as P
UTC = dt.timezone.utc
KEY = '2026-12-22'; END = dt.datetime(2026, 12, 22, 15, tzinfo=UTC).timestamp(); NOW = dt.datetime(2026, 12, 22, 16, tzinfo=UTC)
CAT = {str(i): [f'Item {chr(64 + i)}', ''] for i in range(1, 27)}


def week():
    return dict(v=1, house=113, kind='weekly', key=KEY, start=END - 7 * 86400, end=END, salesKnown=True,
                indexes=[['gl100', 100, 106, 6], ['herbs', 100, 60, -40], ['raidprep', 100, 70, -30]],
                risers=[[i, 20000, 20000 * (1 + p / 100), p, 300 + i] for i, p in ((1, 140), (2, 60), (3, 35), (4, 12), (5, 8))],
                fallers=[[i, 40000, 40000 * (1 + p / 100), p, 500 + i] for i, p in ((6, -55), (7, -30), (8, -20), (9, -10), (10, -6))],
                sparks={},
                flips=dict(found=10, paid=8, reached=7, rows=[[11, END - 3600, 10000, 20000, 8000, 19000, 90, 1, 50]]),
                crafts=dict(found=4, rows=[[12, END, 50000, 40, 900000, 30], [13, END, 50000, 40, 400000, 20], [14, END, 1, 1, 70000, 5]]),
                volume=dict(perDay=7_700_000_000, prevPerDay=7_000_000_000, change=10.0),
                highs=[[15, 600000, END, 500000, 30, 40], [16, 90000, END, 80000, 30, 40]],
                raid=dict(soldPerDay=222721, prevSoldPerDay=192000, change=16.0005))


NUM_WORDS = r"\b(zero|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve|twenty|thirty|forty|fifty|hundred|thousand|million|percent|gold|silver|copper|doubled|tripled|half)\b"


def numbers(text):
    return re.findall(r"\d[\d,.]*\d|\d", text.replace("GoldCandle one hundred", ""))


def allowed(r):
    """Every spoken form a figure in the recap can take, made with produce.py's own speech helpers."""
    out = set()
    def add(s): out.update(numbers(s))
    for rows in (r['risers'], r['fallers']):
        for x in rows: add(P.speech_gold(x[1])); add(P.speech_gold(x[2])); add(P.speech_pct(x[3])); add(f"{round(x[4]):,}")
    for x in r['indexes']: add(P.speech_pct(x[3]))
    for x in r['highs']: add(P.speech_gold(x[1])); add(P.speech_gold(x[3])); add(str(x[4]))
    for x in r['crafts']['rows']: add(P.speech_gold(x[4])); add(P.speech_pct(x[5]))
    for x in r['flips']['rows']: add(P.speech_gold(x[4]))
    add(str(r['flips']['found'])); add(str(r['flips']['reached']))
    add(P.speech_amount(r['volume']['perDay'] / 10000)); add(P.speech_pct(r['volume']['change'])); add(P.speech_pct(r['raid']['change']))
    return out


TIPS = {10: {'en': [['Requires Level 49'], ['Use: Restores 1,350 to 2,250 mana. (2 Min Cooldown)', 'g'], ['"Tastes like old boots."', 'y']], 's': 2500},
        9: {'en': [['Crafting Reagent', 'b']]},
        8: {'en': [['Use: Teleports you to Shattrath City.', 'g']]},          # later expansion: never aired
        7: {'en': [['Use: Summons the banner of Grommash.', 'g']]},           # a name no list knows: never aired
        6: {'en': [['Use: Dropped by the pirates of Stranglethorn.', 'g']]},  # a drop claim: never aired
        1: {'en': [['Use: Increases Agility by 25 for 1 hr.', 'g']], 's': 120}}


class ItemOfTheWeek(unittest.TestCase):
    """ROADMAP W12: the busiest item read this week, told with its own tooltip text and nothing else."""
    def cat(self):
        c = dict(CAT); c['10'] = ['Item J', '', 1, 0, 1, '134856']; return c

    def build(self, tips=TIPS, r=None):
        return PC.build(r or week(), self.cat(), KEY, NOW, tips=lambda i: tips.get(int(i)))

    def seg(self, segs):
        return next((s for s in segs if s['name'] == 'item of the week'), None)

    def test_busiest_item_with_its_own_tooltip_after_the_record_highs(self):
        segs = self.build(); names = [s['name'] for s in segs]
        self.assertEqual(names[names.index('record highs') + 1:names.index('workbench') + 1], ['item of the week', 'workbench'])
        seg = self.seg(segs); said = [l['text'] for l in seg['lines']]
        self.assertEqual(seg['item'], 10); self.assertEqual(seg['lines'][0]['who'], 'grix')
        self.assertTrue(all(l['who'] == 'fenwick' and l['fact'] for l in seg['lines'][1:]))
        self.assertEqual(said[1:], ["This week it's Item J, the busiest of this week's risers and fallers, with about 510 sold a day.",
                                    'The game files it under Potion.',
                                    'Its tooltip says, on use: Restores 1,350 to 2,250 mana. The cooldown is 2 minutes.',
                                    'It requires level 49.', 'And its flavour text reads: Tastes like old boots.',
                                    'A vendor pays 25 silver for one.'])

    def test_every_figure_is_from_the_recap_or_the_tooltip(self):
        ok = allowed(week()) | set(numbers(str(TIPS[10]['en']))) | set(numbers(P.speech_gold(TIPS[10]['s'])))
        for l in self.seg(self.build())['lines']:
            for n in numbers(l['text']): self.assertIn(n, ok, l['text'])

    def test_the_next_busiest_when_the_busiest_has_no_tooltip(self):
        seg = self.seg(self.build({k: v for k, v in TIPS.items() if k != 10}))
        self.assertEqual(seg['item'], 9)
        self.assertIn("one of the busiest of this week's risers and fallers, with about 509 sold a day", seg['lines'][1]['text'])
        self.assertEqual(seg['lines'][-1]['text'], 'The game marks it as a crafting reagent.')     # no vendor price in its tooltip

    def test_skipped_without_tooltip_facts_or_when_switched_off(self):
        self.assertIsNone(self.seg(self.build({k: TIPS[k] for k in (8, 7, 6)})))     # only lines that can't air
        self.assertIsNone(self.seg(self.build({})))
        self.assertIsNone(self.seg(PC.build(week(), self.cat(), KEY, NOW)))           # no tooltips given
        import os
        os.environ['GOLDCANDLE_PODCAST_ITEM'] = 'off'
        try: self.assertIsNone(self.seg(self.build()))
        finally: os.environ.pop('GOLDCANDLE_PODCAST_ITEM')
        def broken(i): raise OSError('offline')
        self.assertIsNone(self.seg(PC.build(week(), self.cat(), KEY, NOW, tips=broken)))

    def test_the_gate_refuses_later_lore_unknown_names_drops_and_advice(self):
        self.assertFalse(PC.tooltip_ok('Its tooltip says, on use: Teleports you to Shattrath City.', 'Item'))
        self.assertFalse(PC.tooltip_ok('Its tooltip says, on use: Summons the banner of Grommash.', 'Item'))
        self.assertFalse(PC.tooltip_ok('Its tooltip says, on use: Dropped by pirates.', 'Item'))
        self.assertFalse(PC.tooltip_ok('And its flavour text reads: Buy low, sell high.', 'Item'))
        self.assertFalse(PC.tooltip_ok('And its flavour text reads: A gift from Gallywix.', 'Item'))
        self.assertTrue(PC.tooltip_ok('Its tooltip says, on use: Increases Agility by 25 for 1 hour.', 'Item'))
        self.assertTrue(PC.tooltip_ok('And its flavour text reads: Brewed in Booty Bay.', 'Item'))          # Forever-era place
        self.assertTrue(PC.tooltip_ok("Its tooltip says, on use: Restores the Sapphire's shine.", 'Blue Sapphire'))  # its own name
        import show_lines
        for t in PC.TO_ITEM: self.assertEqual(show_lines.vet(t), [], t)

    def test_no_sales_figures_means_the_biggest_move(self):
        r = week(); r['salesKnown'] = False
        seg = self.seg(self.build(r=r))
        self.assertEqual(seg['item'], 1)
        self.assertEqual(seg['lines'][1]['text'], "This week it's Item A, one of the week's movers.")
        self.assertIn('Its tooltip says, on use: Increases Agility by 25 for 1 hour.', [l['text'] for l in seg['lines']])
        self.assertNotIn('sold', ' '.join(l['text'] for l in seg['lines']))

    def test_long_lines_are_cut_to_the_first_sentence_and_short_units_said_in_words(self):
        long = 'Increases damage done by magical spells and effects by up to 150 for 2 hrs. ' + 'You can only have one of these at a time and it stays through death as well. ' * 2
        facts = PC.tooltip_facts(None, {'en': [['Use: ' + long, 'g']]}, 'Flask')
        self.assertEqual(facts, ['Its tooltip says, on use: Increases damage done by magical spells and effects by up to 150 for 2 hours.'])
        self.assertEqual(PC._spoken('Heals for 30 sec. and 1 min'), 'Heals for 30 seconds and 1 minute')
        self.assertEqual(PC.tooltip_facts(None, {'en': [['Use: Restores 640 to 960 health.  Tastes good. (30 Mins Cooldown)', 'g']]}, 'Bread'),
                         ['Its tooltip says, on use: Restores 640 to 960 health. Tastes good. The cooldown is 30 minutes.'])
        self.assertEqual(PC.tooltip_facts(None, {'en': [['Use: Restores 640 health. (1 Hour, 30 Min Cooldown)', 'g']]}, 'Bread'),
                         ['Its tooltip says, on use: Restores 640 health.'])

    def test_notes_name_the_tooltip_source(self):
        segs = self.build()
        self.assertIn('tip/10.json', PC.notes(segs, week(), KEY))
        texts = [l['text'] for s in segs for l in s['lines']]
        self.assertEqual(len(texts), len(set(texts)))


class Podcast(unittest.TestCase):
    def setUp(self):
        self.segs = PC.build(week(), CAT, KEY, NOW)
        self.lines = [l for s in self.segs for l in s['lines']]

    def test_running_order_and_all_four_anchors(self):
        self.assertEqual([s['name'] for s in self.segs],
                         ['cold open', 'hello', 'market', 'risers', 'fallers', 'record highs', 'workbench', 'sign-off'])
        self.assertEqual({l['who'] for l in self.lines}, set(PC.WHO))
        self.assertIn('Item A', self.segs[0]['lines'][0]['text'])                 # biggest verified move first
        self.assertIn('more than doubled', self.segs[0]['lines'][0]['text'])

    def test_five_risers_and_fallers_each_with_a_reaction(self):
        risers = next(s for s in self.segs if s['name'] == 'risers')['lines']
        self.assertEqual(sum(l['fact'] for l in risers), 5)
        # The tight episode (default since Dec 22, Kevin: less filler): Zip reacts after the first item only. The looser one
        # (GOLDCANDLE_TIGHT=0) has her warm-up and a reaction after each item.
        self.assertEqual(sum(l['who'] == 'zip' for l in risers), 1 if PC.tight() else 6)
        self.assertEqual(risers[1]['who'], 'grix' if PC.tight() else 'zip')

    def test_tight_keeps_every_figure_and_cuts_only_talk(self):
        import os
        os.environ['GOLDCANDLE_TIGHT'] = '0'
        try: loose = [l for s in PC.build(week(), CAT, KEY, NOW) for l in s['lines']]
        finally: os.environ.pop('GOLDCANDLE_TIGHT')
        tight = [l for s in PC.build(week(), CAT, KEY, NOW) for l in s['lines']]
        self.assertEqual([l['text'] for l in loose if l['fact']], [l['text'] for l in tight if l['fact']])
        talk = lambda ls: sum(len(l['text'].split()) for l in ls if not l['fact'])
        self.assertLess(talk(tight), 0.7 * talk(loose))

    def test_every_spoken_number_is_in_the_recap(self):
        ok = allowed(week())
        for l in self.lines:
            for n in numbers(l['text']): self.assertIn(n, ok, l['text'])

    def test_talk_has_no_figures_or_advice(self):
        for l in self.lines:
            if l['fact'] or l['text'] == PC.CTA: continue
            self.assertFalse(numbers(l['text']), l['text'])
            self.assertFalse(re.search(NUM_WORDS, l['text'], re.I), l['text'])
            self.assertFalse(re.search(r"\b(buy|sell|invest|should|predict|tomorrow|guarantee|because)\b", l['text'], re.I), l['text'])

    def test_newsroom_and_faction_gap_segments(self):
        news = [('Monday', ['Blizzard posted new hotfixes for WoW Forever. Hotfixes.', 'Fixed a bug.'])]
        gap = ["Item B: 2 gold on Horde, 3 gold on Alliance. That's 33 percent less on Horde."]
        segs = PC.build(week(), CAT, KEY, NOW, news=news, gap=gap)
        names = [s['name'] for s in segs]
        self.assertEqual(names[-3:], ['newsroom', 'faction gap', 'sign-off'])
        room = segs[names.index('newsroom')]['lines']
        self.assertTrue(any(l['text'].startswith('From Monday: Blizzard posted') and l['who'] == 'fenwick' for l in room))
        self.assertEqual(segs[names.index('faction gap')]['lines'][-1], dict(who='zip', text=gap[0], fact=True))
        for s in segs:
            for l in s['lines']:
                if not l['fact'] and l['text'] != PC.CTA: self.assertFalse(numbers(l['text']), l['text'])

    def test_news_week_keeps_the_latest_days_and_drops_just(self):
        import news
        keep = news.blizzard_episode
        def fake(tracker, loader, catalog, prices, key, now, *a):
            if key in ('2026-12-16', '2026-12-18', '2026-12-20', '2026-12-21'):
                return dict(scenes=[dict(voice=f'Blizzard just posted news for {key}.')] + [dict(voice=f'Change {i}.') for i in range(4)])
        news.blizzard_episode = fake
        try: out = PC.news_week(week(), CAT, KEY, {}, None, {})
        finally: news.blizzard_episode = keep
        self.assertEqual([d for d, _ in out], ['Friday', 'Sunday', 'Monday'])
        self.assertLessEqual(sum(len(s) for _, s in out), PC.NEWS_LINES)
        self.assertTrue(all(s[0].startswith('Blizzard posted news') for _, s in out))

    def test_no_line_twice(self):
        texts = [l['text'] for l in self.lines]
        self.assertEqual(len(texts), len(set(texts)))
        zip_reacts = [l['text'].split('. ')[0] for l in self.lines if l['who'] == 'zip']
        self.assertTrue(all(a != b for a, b in zip(zip_reacts, zip_reacts[1:])), zip_reacts)

    def test_same_week_same_script_new_week_new_talk(self):
        self.assertEqual(PC.text_of(self.segs), PC.text_of(PC.build(week(), CAT, KEY, NOW)))
        r = week(); key2 = '2026-12-29'; end2 = END + 7 * 86400; r.update(key=key2, start=end2 - 7 * 86400, end=end2)
        other = PC.build(r, CAT, key2, NOW + dt.timedelta(days=7))
        talk = lambda segs: [l['text'] for s in segs for l in s['lines'] if not l['fact']]
        self.assertNotEqual(talk(self.segs), talk(other))

    def test_no_episode_without_a_verified_market(self):
        r = week(); r['indexes'] = []
        self.assertIsNone(PC.build(r, CAT, KEY, NOW))
        r = week(); r['house'] = 110
        with self.assertRaises(ValueError): PC.build(r, CAT, KEY, NOW)

    def test_notes_list_figures_source_and_disclosure(self):
        n = PC.notes(self.segs, week(), KEY)
        self.assertIn('weekly-2026-12-22.json', n); self.assertIn('AI anchors with AI voices', n); self.assertIn('not advice', n)
        self.assertIn('Item A. It more than doubled', n)

    def test_length_fills_the_plan(self):
        words = sum(len(l['text'].split()) for l in self.lines)
        # a full week reads for several minutes at about 150 words a minute (3 in the tight episode, which keeps every figure)
        self.assertGreater(words / 150, 3.0 if PC.tight() else 3.5)


def fake_voice(text, wav, who, engine, refs):
    """A stand-in voice for the render tests: a buzzy tone with syllables, about as long as the line would read."""
    import wave, numpy as np
    sr = 24000; secs = 0.3 + 0.33 * len(text.split()); t = np.arange(int(secs * sr)) / sr
    f0 = dict(grix=120, zip=210, fenwick=105, mags=95)[who]
    y = sum(np.sin(2 * np.pi * f0 * k * t) / k for k in range(1, 12)) * (0.55 + 0.45 * np.sin(2 * np.pi * 4.2 * t)) ** 2
    y = (0.5 * y / np.abs(y).max() * 32767).astype('<i2')
    with wave.open(str(wav), 'wb') as w: w.setnchannels(1); w.setsampwidth(2); w.setframerate(sr); w.writeframes(y.tobytes())


class ByEar(unittest.TestCase):
    """ROADMAP W5: the harbour under the cold open only, one padded ship's bell per segment change, a lower bell before the
    sign-off; GOLDCANDLE_PODCAST_EAR=off gives back the Dec 22 stings."""
    def setUp(self):
        self.segs = PC.build(week(), CAT, KEY, NOW)

    def test_one_bell_per_segment_change_and_a_low_bell_to_sign_off(self):
        before, after = PC.cues(self.segs, ear=True)
        names = [s['name'] for s in self.segs]
        self.assertIsNone(before[0]); self.assertEqual(names[0], 'cold open')
        self.assertEqual(before[names.index('hello')], 'opening')
        self.assertEqual(before[-1], 'bell_low'); self.assertEqual(after, 'closing')
        self.assertEqual(before.count('bell'), len(self.segs) - 3)
        self.assertNotIn('turn', before); self.assertNotIn('coins', before)

    def test_switch_off_keeps_the_old_stings(self):
        import os
        self.assertEqual(PC.cues(self.segs, ear=False), ([s['sting'] for s in self.segs], None))
        os.environ['GOLDCANDLE_PODCAST_EAR'] = 'off'
        try: self.assertFalse(PC.by_ear()); self.assertEqual(PC.cues(self.segs)[1], None)
        finally: os.environ.pop('GOLDCANDLE_PODCAST_EAR')
        self.assertTrue(PC.by_ear())

    def test_harbour_stays_under_the_voice_and_stops_after_the_cold_open(self):
        import numpy as np, goblin_audio as G
        sr = G.SR; lead = int(PC.HARBOUR_LEAD * sr); t = np.arange(4 * sr) / sr
        voice = (0.9 * np.sin(2 * np.pi * 150 * t) * (np.sin(2 * np.pi * 3 * t) > -0.5)).astype(np.float32)
        later = (0.5 * np.sin(2 * np.pi * 300 * np.arange(6 * sr) / sr)).astype(np.float32)
        mix = np.concatenate([np.zeros(lead, np.float32), voice, later]); cold_end = lead + len(voice)
        out = PC.add_harbour(mix, cold_end, 7, sr)
        tail = cold_end + int(PC.HARBOUR_TAIL * sr)
        np.testing.assert_array_equal(out[tail:], mix[tail:])                         # nothing after the cold open
        rms = lambda x: float(np.sqrt(np.mean(np.square(x))))
        self.assertGreater(rms(out[:lead]), 0.02)                                     # heard alone before the first word
        under = out[lead:cold_end] - mix[lead:cold_end]
        self.assertGreater(20 * np.log10(rms(voice) / rms(under)), 18)               # well under the voice

    def test_harbour_fits_a_cold_open_of_any_length(self):
        """Dec 24: a cold open whose length rounded down in seconds left the bed one sample short, and the mix crashed after
        every line had been read (493,440 samples)."""
        import numpy as np, goblin_audio as G
        for cold in (493440 - int(PC.HARBOUR_TAIL * G.SR), 300001, 300007):
            mix = np.zeros(cold + 3 * G.SR, np.float32)
            self.assertEqual(len(PC.add_harbour(mix, cold, 3, G.SR)), len(mix))

    def test_render_keeps_podcast_loudness(self):
        """-16 LUFS integrated (within 1 LU) and true peak at or under -1 dBTP, measured with ffmpeg's ebur128, with the
        harbour and bells on and off."""
        import os, re, subprocess as sp, tempfile
        segs = [dict(name='cold open', sting=None, lines=[PC.line('grix', self.segs[0]['lines'][0]['text'], True)]),
                dict(name='hello', sting='opening', lines=[PC.line('grix', PC.INTRO[0])]),
                dict(name='market', sting='turn', lines=[PC.line('fenwick', 'The GoldCandle one hundred index rose 6 percent this week.', True)]),
                dict(name='sign-off', sting='closing', lines=[PC.line('grix', PC.OUTRO[0]), PC.line('grix', PC.CTA)])]
        keep = PC.speak; PC.speak = fake_voice
        try:
            for ear in ('on', 'off'):
                os.environ['GOLDCANDLE_PODCAST_EAR'] = ear
                with tempfile.TemporaryDirectory() as tmp:
                    mp3 = PC.render(segs, tmp, KEY, 'natural')
                    log = sp.run(['ffmpeg', '-hide_banner', '-nostats', '-i', str(mp3), '-af', 'ebur128=peak=true', '-f', 'null', '-'],
                                 capture_output=True, text=True).stderr
                    summary = log[log.rindex('Summary:'):]
                    i = float(re.search(r'I:\s+(-?[\d.]+) LUFS', summary).group(1)); tp = float(re.search(r'Peak:\s+(-?[\d.]+) dBFS', summary).group(1))
                    self.assertLess(abs(i + 16), 1.0, (ear, i)); self.assertLessEqual(tp, -1.0, (ear, tp))
        finally:
            PC.speak = keep; os.environ.pop('GOLDCANDLE_PODCAST_EAR', None)

    def test_long_breaths_are_shortened_and_no_word_is_cut(self):
        """Kevin, Dec 24: "the podcast seem pretty slow [with] breaks between words"."""
        import numpy as np
        sr = 24000; tone = lambda s, g=0.5: (g * np.sin(2 * np.pi * 220 * np.arange(int(s * sr)) / sr)).astype(np.float32)
        z = lambda s: np.zeros(int(s * sr), np.float32); spoken = lambda x: float(np.square(x).sum())
        x = np.concatenate([z(0.4), tone(0.5), z(0.15), tone(0.5), z(1.0), tone(0.5), tone(0.1, 0.02), z(0.5)])
        y = PC.tighten(x, sr)
        self.assertAlmostEqual(spoken(y) / spoken(x), 1.0, places=2)                  # every word is still there, the quiet end too
        # 0.15 s stays; 1 s becomes 0.2 + 0.3 x 0.8 = 0.44; the silence around the line goes, but for a few hundredths
        self.assertAlmostEqual(len(y) / sr, 0.5 + 0.15 + 0.5 + 0.44 + 0.6 + 0.12, delta=0.05)
        self.assertLess(float(np.abs(np.diff(y)).max()), 0.1)                         # and nothing clicks
        np.testing.assert_array_equal(PC.tighten(z(1.0), sr), z(1.0))

    def test_the_next_host_comes_in_over_the_ringing_bell(self):
        import json, os, tempfile
        segs = [dict(name='cold open', sting=None, lines=[PC.line('grix', 'A big week.', True)]),
                dict(name='hello', sting='opening', lines=[PC.line('grix', PC.INTRO[0])]),
                dict(name='market', sting='turn', lines=[PC.line('fenwick', 'The index rose 6 percent.', True)]),
                dict(name='sign-off', sting='closing', lines=[PC.line('grix', PC.OUTRO[0])])]
        keep = PC.speak; PC.speak = fake_voice; got = {}
        try:
            for pace in ('brisk', 'slow'):
                os.environ['GOLDCANDLE_PODCAST_PACE'] = pace
                with tempfile.TemporaryDirectory() as tmp:
                    PC.render(segs, tmp, KEY, 'natural'); got[pace] = json.loads((pathlib.Path(tmp) / 'timeline.json').read_text())
        finally: PC.speak = keep; os.environ.pop('GOLDCANDLE_PODCAST_PACE', None)
        change = lambda t: t['segments'][2]['lines'][0]['start'] - t['segments'][1]['lines'][-1]['end']
        self.assertLess(change(got['brisk']), 1.1); self.assertGreater(change(got['slow']), 3.0)
        self.assertLess(got['brisk']['seconds'], got['slow']['seconds'])
        for a, b in zip(got['brisk']['segments'], got['slow']['segments']):
            self.assertEqual([l['text'] for l in a['lines']], [l['text'] for l in b['lines']])



class Voice(unittest.TestCase):
    def test_natural_voice_has_no_pitch_or_formant_shift(self):
        import os, voices
        for a in voices.PROFILES:
            self.assertTrue(all('rubberband' not in c and 'asetrate' not in c for c in voices.effect_chain(a, 24000, 'up')))
        os.environ['GOLDCANDLE_VOICE'] = 'classic'
        try: self.assertIn('rubberband', voices.effect_chain('grix', 24000)[0])
        finally: del os.environ['GOLDCANDLE_VOICE']


class Publish(unittest.TestCase):
    def test_off_without_the_switch_file_and_settings(self):
        import podcast_publish as PP, tempfile, pathlib
        from unittest import mock
        # The switch file is Kevin's yes (on since Dec 23, "Start posting"); without it nothing posts.
        with tempfile.TemporaryDirectory() as d, mock.patch.object(PP, 'SWITCH', pathlib.Path(d) / 'GOLDCANDLE_PODCAST_AUTOPOST'):
            ok, why = PP.ready({k: 'x' for k in PP.R2_KEYS} | {'PODCAST_EMAIL': 'a@b.c'})
            self.assertFalse(ok); self.assertIn('GOLDCANDLE_PODCAST_AUTOPOST', why)
        self.assertEqual(PP.email({}), 'kcaronprojects@gmail.com')               # Kevin's pick, public in the feed


class PickedVoices(unittest.TestCase):
    def test_kevins_picks_are_locked_to_the_samples_he_heard(self):
        import os, voices, voice_compare
        self.assertEqual(voices.QWEN_ANCHORS, ('grix', 'mags', 'fenwick'))          # Grix C, Mags C, Fenwick C; Zip A
        for a in voices.QWEN_ANCHORS:
            self.assertTrue((voices.VOICE_DIR / f'{a}.mp3').is_file())
            self.assertEqual(voices.REF_TEXT[a], voice_compare.LINES[a])           # the words the sample says
        os.environ.pop('QWEN_PYTHON', None)
        self.assertFalse(voices.qwen_available('grix'))                            # no engine: Kokoro fallback
        self.assertFalse(voices.qwen_available('zip'))


class Feed(unittest.TestCase):
    def test_feed_has_the_tags_apple_and_spotify_need(self):
        import podcast_feed as F, xml.etree.ElementTree as ET
        ep = dict(key=KEY, title='GoldCandle Weekly: Dec 22 & more', notes='Item A <b> more than doubled', file='ep.mp3',
                  bytes=1234567, seconds=601.4, published=END)
        xml = F.feed([ep], 'https://data.kcaron.top/podcast/', 'https://data.kcaron.top/podcast/cover.jpg', 'show@example.com')
        root = ET.fromstring(xml); ch = root.find('channel'); it = '{http://www.itunes.com/dtds/podcast-1.0.dtd}'
        for tag in ('title', 'description', 'language', f'{it}image', f'{it}category', f'{it}explicit'): self.assertIsNotNone(ch.find(tag), tag)
        item = ch.find('item'); enc = item.find('enclosure')
        self.assertEqual((enc.get('length'), enc.get('type')), ('1234567', 'audio/mpeg'))
        self.assertEqual(item.find('guid').text, 'goldcandle-weekly-2026-12-22')
        self.assertEqual(item.find(f'{it}duration').text, '00:10:01')
        self.assertEqual(ch.find(f'{it}owner/{it}email').text, 'show@example.com')
        self.assertIsNone(ET.fromstring(F.feed([ep], 'https://x/', 'https://x/c.jpg')).find(f'channel/{it}owner'))  # no email unless given

    def test_titles_leave_out_the_show_name_and_descriptions_fit_4000(self):
        import podcast_feed as F, podcast_publish as PP, xml.etree.ElementTree as ET
        self.assertEqual(PP.title(KEY), 'The week of December 22, 2026')
        notes = 'Head\n\nThis week\'s figures:\n' + '\n'.join(f'- Item {i} rose {i} percent, a long figure line ' + 'x' * 80 for i in range(80)) + \
                '\n\nData: source line.\nPrices are auction house estimates in game gold, not advice. AI anchors with AI voices.'
        cut = F.fit(notes)
        self.assertLessEqual(len(cut), F.DESCRIPTION_MAX); self.assertIn('AI anchors with AI voices', cut); self.assertIn('Data: source line.', cut)
        self.assertRegex(cut, r'- and \d+ more figures in the episode\.')
        self.assertEqual(F.fit('short'), 'short')
        self.assertNotIn('<', ET.fromstring(F.feed([dict(key=KEY, title='a <b>', notes='x <i> y', file='e.mp3', bytes=1, seconds=60, published=END)], 'https://x/', 'https://x/c.jpg')).find('channel/item/description').text)
        ep = dict(key=KEY, title=PP.title(KEY), notes=notes, file='ep.mp3', bytes=10, seconds=600, published=END)
        xml = F.feed([ep], 'https://data.kcaron.top/podcast/', 'https://data.kcaron.top/podcast/cover.jpg', 'show@example.com')
        self.assertEqual(PP.check_feed(xml), [])
        self.assertEqual(ET.fromstring(xml).find('channel/{http://www.w3.org/2005/Atom}link').get('href'), F.FEED_URL)

    def test_check_feed_names_what_apple_and_spotify_would_refuse(self):
        import podcast_feed as F, podcast_publish as PP
        ep = dict(key=KEY, title='GoldCandle Weekly: week', notes='n', file='ep.mp3', bytes=0, seconds=600, published=END)
        bad = PP.check_feed(F.feed([ep, dict(ep)], 'http://x/', 'https://x/c.gif'))
        for want in ('no owner email', 'itunes:image', 'share a guid', 'repeats the show', 'no length', 'not https'):
            self.assertTrue(any(want in b for b in bad), (want, bad))
        self.assertIn('not valid XML', PP.check_feed('<rss')[0])


class PublishSafety(unittest.TestCase):
    def test_a_week_already_in_the_feed_keeps_its_first_date_and_a_new_file_name(self):
        import json, tempfile, pathlib, podcast_publish as PP
        with tempfile.TemporaryDirectory() as tmp:
            out = pathlib.Path(tmp); (out / 'ep.mp3').write_bytes(b'abc'); (out / 'notes.txt').write_text('n')
            (out / 'episode.json').write_text(json.dumps(dict(key=KEY, file='ep.mp3', bytes=3, seconds=500)))
            e = PP.entry(out, [dict(key=KEY, published=123), dict(key='2026-12-15', published=99)])
            self.assertEqual(e['published'], 123)
            self.assertRegex(e['file'], r'^goldcandle-weekly-2026-12-22-[0-9a-f]{8}\.mp3$')
            (out / 'ep.mp3').write_bytes(b'abcd'); self.assertNotEqual(PP.entry(out)['file'], e['file'])
            self.assertGreater(PP.entry(out)['published'], 10 ** 9)

    def test_a_failed_read_of_the_episode_list_stops_the_publish(self):
        import io, urllib.error, podcast_publish as PP
        env = dict(R2_ACCOUNT_ID='a', R2_ACCESS_KEY_ID='b', R2_SECRET_ACCESS_KEY='c', R2_BUCKET='d')
        def missing(url, timeout=0): raise urllib.error.HTTPError(url, 404, 'nf', {}, io.BytesIO())
        def down(url, timeout=0): raise urllib.error.HTTPError(url, 503, 'down', {}, io.BytesIO())
        self.assertEqual(PP.listed(env, get=missing), [])
        with self.assertRaises(urllib.error.HTTPError): PP.listed(env, get=down)

    def test_byte_ranges_and_type_are_checked_after_an_upload(self):
        import podcast_publish as PP
        class R:
            def __init__(s, status, ctype): s.status, s.headers = status, {'Content-Type': ctype}
            def __enter__(s): return s
            def __exit__(s, *a): return False
        self.assertEqual(PP.served('https://x/e.mp3', get=lambda req, timeout=0: R(206, 'audio/mpeg')), [])
        self.assertEqual(len(PP.served('https://x/e.mp3', get=lambda req, timeout=0: R(200, 'application/octet-stream'))), 2)

    def test_the_tuesday_run_waits_for_this_weeks_recap(self):
        t = [0.0]; tries = []
        def read():
            tries.append(t[0])
            if len(tries) < 3: raise OSError('404')
            return 'recap'
        self.assertEqual(PC.wait_for(read, 90, sleep=lambda s: t.__setitem__(0, t[0] + s), clock=lambda: t[0]), 'recap')
        self.assertEqual(tries, [0, 300, 600])
        with self.assertRaises(OSError): PC.wait_for(lambda: (_ for _ in ()).throw(OSError('404')), 0)


if __name__ == '__main__':
    unittest.main()
