import unittest, datetime as dt
from produce import *
UTC=dt.timezone.utc
NOW=dt.datetime(2026,12,17,15,tzinfo=UTC)
KEY='2026-12-17'; END=dt.datetime(2026,12,17,13,tzinfo=UTC).timestamp()
CAT={'1':['Test Potion','Potion test'], '2':['Test Herb','Herbe test']}
def recap():
    return dict(v=1,house=113,kind='daily',key=KEY,start=END-86400,end=END,indexes=[['gl100',100,95,-5]],
                risers=[[1,20000,40000,100,200]],fallers=[[2,40000,20000,-50,350]],sparks={'1':[20000,22000,None,40000]},salesKnown=False)
class PipelineTests(unittest.TestCase):
    def test_date_before_cutoff(self):
        self.assertEqual(key_for('daily',NOW.replace(hour=13,minute=20)),'2026-12-16')
    def test_english_gold(self):
        self.assertEqual(gold(42998),'4g 29s 98c')
        self.assertEqual(speech_gold(42998),'4 gold, 30 silver')
        self.assertEqual(speech_gold(1730000),'173 gold')
        self.assertEqual(speech_gold(4250),'42 silver, 50 copper')
    def test_verified_episode(self):
        e=recap_episode(recap(),CAT,'daily',KEY,NOW)
        self.assertEqual(e['scenes'][0]['metric'],'+100%')
        self.assertEqual(e['scenes'][0]['title'],'Test Potion')
        self.assertEqual(e['scenes'][1]['label'],'MARKET INDEX')
        self.assertEqual(e['scenes'][2]['metric'],'−50%')
        self.assertEqual(len(e['scenes']),3)
        self.assertTrue(metadata(e)['approval_required'])
        self.assertIn('play.google.com',metadata(e)['youtube']['description'])
    def test_wrong_house_or_period(self):
        for k,v in [('house',110),('end',END-1),('start',END-1),('key','2026-12-16')]:
            r=recap();r[k]=v
            with self.assertRaises(ValueError):recap_episode(r,CAT,'daily',KEY,NOW)
    def test_stale(self):
        with self.assertRaises(ValueError):recap_episode(recap(),CAT,'daily',KEY,NOW+dt.timedelta(days=3))
    def test_inconsistent_or_illiquid(self):
        r=recap();r['risers']=[[1,20000,40000,5,200]];r['fallers']=[[2,40000,20000,-50,1]]
        self.assertIsNone(recap_episode(r,CAT,'daily',KEY,NOW))
    def test_alert_seven_day_not_24_hour(self):
        data={'t':NOW.timestamp(),'items':{'1':[10,40000,50,4,35000,20000,200]}}
        e=alert_episode(data,CAT,KEY,NOW)
        self.assertEqual(e['scenes'][0]['metric'],'+100%')
        self.assertIn('seven day average',e['scenes'][0]['voice'])
        self.assertTrue(e['scenes'][0]['voice'].startswith('Market alert.'))
        self.assertEqual(e['ticker'][0],('7D AVG 2g','gold'))
        self.assertEqual(e['scenes'][0]['before_key'],'7D AVERAGE')
    def test_price_watch_stale_or_no_sales(self):
        self.assertIsNone(alert_episode({'t':NOW.timestamp()-14400,'items':{}},CAT,KEY,NOW))
        data={'t':NOW.timestamp(),'items':{'1':[10,40000,50,4,35000,20000,-1]}}
        self.assertIsNone(alert_episode(data,CAT,KEY,NOW))
    def test_alert_item_must_be_current(self):
        data={'t':NOW.timestamp(),'items':{'1':[10,40000,50,4,35000,20000,200]}}
        self.assertIsNone(alert_episode(data,CAT,KEY,NOW,lambda _: {'items':{'1':{'h':[[1,1,40000]]}}}))
        self.assertIsNotNone(alert_episode(data,CAT,KEY,NOW,lambda _: {'items':{'1':{'h':[[int(NOW.timestamp())//3600,1,40000]]}}}))
    def test_weekly_reset_day(self):
        # The weekly runs reset to reset (US: Tuesday 15:00 UTC) and is ready from 15:30 UTC on the reset day.
        tuesday=dt.datetime(2026,12,22,15,30,tzinfo=UTC)
        self.assertEqual(key_for('weekly',tuesday),'2026-12-22')
        self.assertEqual(key_for('weekly',tuesday.replace(hour=15,minute=29)),'2026-12-15')
        self.assertEqual(key_for('weekly',tuesday.replace(hour=13)),'2026-12-15')
        self.assertEqual(key_for('weekly',dt.datetime(2026,12,21,14,tzinfo=UTC)),'2026-12-15')  # Monday
        self.assertEqual(key_for('weekly',dt.datetime(2026,12,28,23,tzinfo=UTC)),'2026-12-22')
        # The daily of the reset day keeps its 13:30 UTC cutoff.
        self.assertEqual(key_for('daily',tuesday.replace(hour=13,minute=30)),'2026-12-22')
    def test_biggest_move_leads(self):
        r=recap();r['risers']=[[1,20000,24000,20,500]];r['fallers']=[[2,40000,10000,-75,600]]
        e=recap_episode(r,CAT,'daily',KEY,NOW)
        self.assertEqual(e['scenes'][0]['label'],'TOP FALLER')
        self.assertIn('lost more than half its value',e['scenes'][0]['voice'])
        self.assertEqual([x['label'] for x in e['scenes']],['TOP FALLER','MARKET INDEX','TOP GAINER'])
    def test_move_phrases_are_factual(self):
        self.assertEqual(move_phrase(120),'more than doubled')
        self.assertEqual(move_phrase(100),'doubled')
        self.assertEqual(move_phrase(30),'jumped 30 percent')
        self.assertEqual(move_phrase(5),'rose 5 percent')  # spoken without a trailing .0
        self.assertEqual(move_phrase(-10),'fell 10 percent')
        self.assertEqual(move_phrase(-30),'dropped 30 percent')
    def test_period_high_only_when_true(self):
        self.assertEqual(spark_extreme([1,2,3,4],4),'high')
        self.assertEqual(spark_extreme([4,3,2,1],1),'low')
        self.assertIsNone(spark_extreme([1,5,3,4],4))
        self.assertIsNone(spark_extreme([1,2,3,None],3))
    def test_raid_bars_need_consistent_counts(self):
        self.assertEqual(raid_bars(dict(soldPerDay=130,prevSoldPerDay=100,change=30))['after_label'],'130/day')
        self.assertEqual(raid_bars(dict(soldPerDay=130,prevSoldPerDay=100,change=12)),{})
        self.assertEqual(raid_bars(dict(soldPerDay=130,prevSoldPerDay=None,change=30)),{})
    def test_hook_variants_are_deterministic(self):
        a=recap_episode(recap(),CAT,'daily',KEY,NOW)['scenes'][0]['voice']
        self.assertEqual(a,recap_episode(recap(),CAT,'daily',KEY,NOW)['scenes'][0]['voice'])
        self.assertIn('Test Potion',a)
    def test_ticker_uses_only_verified_movers(self):
        r=recap();r['risers'].append([2,30000,36000,20,200]);r['risers'].append([1,30000,36000,99,100])
        e=recap_episode(r,CAT,'daily',KEY,NOW)
        self.assertEqual(e['ticker'],[('TEST HERB +20%','up')])
    def test_news_ticker_has_headline_and_verified_market(self):
        # Dec 19: the news wire only repeated "GOLDCANDLE MARKET NEWS".
        ep={'scenes':[{'title':'A Letter From the WoW Forever Team'}]}
        t=news_ticker(ep,recap(),CAT,KEY,NOW)
        self.assertEqual(t,[('BLIZZARD: A LETTER FROM THE WOW FOREVER TEAM','gold'),('GOLDCANDLE 100 −5.0% IN 24H','down'),
                            ('TEST POTION +100%','up'),('TEST HERB −50%','down')])
        r=recap();r['house']=110   # a recap that fails its checks shows nothing but the headline
        self.assertEqual(news_ticker(ep,r,CAT,KEY,NOW),t[:1])
        self.assertEqual(news_ticker(ep,None,CAT,KEY,NOW),t[:1])
    def test_metadata_discloses_presenter(self):
        from unittest.mock import patch
        e=recap_episode(recap(),CAT,'daily',KEY,NOW)
        with patch.dict('os.environ',{'GOLDCANDLE_TEMPLATE':'broadcast-v2-anchor'}):
            self.assertIn('cartoon presenter',metadata(e)['youtube']['description'])
        with patch.dict('os.environ',{},clear=True):
            self.assertIn('Synthetic narration',metadata(e)['youtube']['description'])
            self.assertTrue(metadata(e)['tiktok']['ai_generated_content_label'])
class ScreenTextTests(unittest.TestCase):
    def test_written_copy_uses_symbols(self):
        from produce import screen_text
        self.assertEqual(screen_text("up 44 percent. The GoldCandle one hundred index rose 3.4 percent over twenty four hours"),
                         "up 44%. The GoldCandle 100 index rose 3.4% over 24 hours")
if __name__=='__main__':unittest.main()
