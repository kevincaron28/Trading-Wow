"""The Dec 18 script polish: every number from the recap, tight enough for Shorts, one voice per desk."""
import unittest, datetime as dt, json, pathlib
from produce import *
import voices
UTC=dt.timezone.utc
NOW=dt.datetime(2026,12,17,15,tzinfo=UTC); KEY='2026-12-17'; END=dt.datetime(2026,12,17,13,tzinfo=UTC).timestamp()
CAT={str(i):[f'Item {i}',''] for i in range(1,9)}
def full():
    return dict(v=1,house=113,kind='daily',key=KEY,start=END-86400,end=END,salesKnown=True,
        indexes=[['gl100',100,90,-10],['herbs',100,60,-40],['raidprep',100,70,-30]],
        risers=[[1,20000,40000,100,200]],fallers=[[2,40000,20000,-50,350]],sparks={},
        flips=dict(found=10,paid=8,reached=7,rows=[[3,END-3600,10000,20000,8000,19000,90,1,50],[4,END-3600,10000,90000,70000,80000,700,1,5],[5,END-3600,10000,90000,70000,0,None,0,500]]),
        crafts=dict(found=4,stillProfitable=2,rows=[[6,END,50000,40,900000,30],[7,END,90000,50,None,None]]),
        volume=dict(perDay=7_700_000_000,prevPerDay=7_653_000_000,change=0.6141),
        highs=[[8,600000,END,500000,30,40]],
        raid=dict(soldPerDay=222721,prevSoldPerDay=192000,change=16.0005,rows=[[1,5000,197500,-46],[2,4000,12000,-40],[3,300,188500,-43],[4,200,280000,-20]]))
def words(e):return sum(len(s['voice'].split()) for s in e['scenes'])
class ScriptPolish(unittest.TestCase):
    def test_flip_rules(self):
        f=best_flip(full()['flips'],CAT)
        self.assertEqual(f[0],3)                      # item 4 sells under 10 a day, item 5 never reached its target
    def test_craft_uses_todays_profit(self):
        self.assertEqual(best_craft(full()['crafts'],CAT)[0],6)
    def test_daily_has_the_extra_stories_within_budget(self):
        e=recap_episode(full(),CAT,'daily',KEY,NOW)
        labels=[s['label'] for s in e['scenes']]
        self.assertEqual(labels[:2],['TOP GAINER','MARKET INDEX'])
        self.assertIn('FLIP OF THE DAY',labels)
        self.assertLessEqual(words(e),WORD_BUDGET['daily'])
        self.assertIn('Herbs moved most: down 40 percent',e['scenes'][1]['voice'])
        self.assertEqual((e['anchor'],e['cta']),('grix',voices.SIGN_OFF['grix']))
    def test_weekly_scorecard_and_records(self):
        r=full();r.update(kind='weekly',start=END-7*86400)
        e=recap_episode(r,CAT,'weekly',KEY,NOW)
        s={x['label']:x for x in e['scenes']}
        self.assertEqual(s['FLIP SCORECARD']['metric'],'7/10')
        self.assertLessEqual(words(e),WORD_BUDGET['weekly'])
    def test_volume_numbers(self):
        self.assertEqual(speech_amount(770004),'about 770 thousand')
        self.assertEqual(speech_amount(1049594),'about 1.05 million')
        self.assertEqual(short_amount(1049594),'1.05M')
        self.assertEqual(short_gold(2680605),'268g');self.assertEqual(short_gold(45700),'4g 57s');self.assertEqual(short_gold(6626),'66s')
    def test_raid_prep(self):
        e=recap_episode(full(),CAT,'raid',KEY,NOW)
        self.assertEqual(e['scenes'][0]['label'],'RAID PREP INDEX')
        self.assertIn('bout 223 thousand flasks, elixirs and potions',e['scenes'][1]['voice'])
        # Dec 23 (Kevin, more information): one card with the top three items and today's price each
        board=next(s for s in e['scenes'] if s.get('rows'))
        self.assertEqual([r['key'] for r in board['rows']][:1],['Item 1'])
        self.assertIn('Item 1, 19 gold, 75 silver',board['voice'])
        self.assertLessEqual(words(e),WORD_BUDGET['raid'])
        import os
        os.environ['GOLDCANDLE_MORE_INFO']='off'   # the switch gives back one card per item, with its move
        try:e=recap_episode(full(),CAT,'raid',KEY,NOW)
        finally:os.environ.pop('GOLDCANDLE_MORE_INFO',None)
        self.assertIn('Item 1',[s['title'] for s in e['scenes']])
        self.assertTrue(any('19 gold, 75 silver' in s['voice'] and 'down 46 percent' in s['voice'] for s in e['scenes']))
        self.assertEqual(e['anchor'],'mags')
    def test_no_advice_words(self):
        for kind in ('daily','raid'):
            text=' '.join(s['voice'] for s in recap_episode(full(),CAT,kind,KEY,NOW)['scenes']).lower()
            for w in ('buy now','sell now','you should','invest','guaranteed'):self.assertNotIn(w,text)
    def test_story_lines_change_shape_but_not_figures(self):
        # media/ROADMAP.md item 38 (Kevin, Dec 21: shows "always original and not repetitive"): a card says its verified
        # figures in a different sentence shape from one day to the next; the figures themselves never change.
        import produce as P, re
        keep=P.check_recap; P.check_recap=lambda *a,**k:None
        try:
            for kind in ('daily','weekly'):
                said={};cards={}
                for i in range(14):
                    key=(dt.date(2026,12,17)+dt.timedelta(days=i)).isoformat()
                    r=full()
                    if kind=='weekly':r.update(kind='weekly',start=END-7*86400)
                    e=recap_episode(r,CAT,kind,key,NOW)
                    self.assertLessEqual(words(e),WORD_BUDGET[kind])
                    for s in e['scenes']:said.setdefault(s['label'],[]).append((i,s['voice']));cards[s['label']]=s
                for label,lines in said.items():
                    card=cards[label]; corpus=" ".join(str(v) for v in card.values() if isinstance(v,(str,int,float)))+" 24"
                    for _,v in lines:   # every figure a shape says is on the card (or the 24 of "in 24 hours")
                        for n in re.findall(r"\d+(?:\.\d+)?",v):self.assertIn(n,re.findall(r"\d+(?:\.\d+)?",corpus),(kind,label,v))
                    for (i,a),(j,b) in zip(lines,lines[1:]):
                        if j==i+1 and label not in ('ALL RULESETS',):self.assertNotEqual(a,b,(kind,label,i))
                    for _,v in lines:
                        for w in ('buy now','sell now','you should','invest','guaranteed'):self.assertNotIn(w,v.lower())
        finally:
            P.check_recap=keep
    def test_alert_detail(self):
        data={'t':NOW.timestamp(),'items':{'1':[10,40000,50,4,35000,20000,300]}}
        e=alert_episode(data,CAT,KEY,NOW)
        self.assertIn('50 listed now',e['scenes'][1]['voice'])
        self.assertEqual(e['anchor'],'zip')
    def test_each_desk_has_its_own_voice(self):
        bases={tuple(p['kokoro']) for p in voices.PROFILES.values()}
        self.assertEqual(len(bases),4)
        for k in ('daily','weekly','alert','raid','news'):self.assertIn(voices.anchor_for(k),voices.SIGN_OFF)
        # Dec 21 (ROADMAP item 36): a 2 s subscribe close; the app link is in the video description
        for line in voices.SIGN_OFF.values():self.assertIn('ubscribe for',line);self.assertIn('WoW Forever deals',line);self.assertLessEqual(len(line.split()),7)
        for p in voices.PROFILES.values():
            self.assertAlmostEqual(sum(w for _,w in p['kokoro']),1.0)   # a blend, not a louder voice
            self.assertLessEqual(p['pitch'],2**(3/12))                   # small lift only (v1 sounded processed)
if __name__=='__main__':unittest.main()
