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
        self.assertEqual(speech_gold(42998),'4 gold, 29 silver, 98 copper')
    def test_verified_episode(self):
        e=recap_episode(recap(),CAT,'daily',KEY,NOW)
        self.assertEqual(e['scenes'][0]['metric'],'+100%')
        self.assertEqual(e['scenes'][0]['title'],'Test Potion')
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
        self.assertEqual(e['scenes'][0]['before_key'],'7D AVERAGE')
    def test_price_watch_stale_or_no_sales(self):
        self.assertIsNone(alert_episode({'t':NOW.timestamp()-14400,'items':{}},CAT,KEY,NOW))
        data={'t':NOW.timestamp(),'items':{'1':[10,40000,50,4,35000,20000,-1]}}
        self.assertIsNone(alert_episode(data,CAT,KEY,NOW))
    def test_alert_item_must_be_current(self):
        data={'t':NOW.timestamp(),'items':{'1':[10,40000,50,4,35000,20000,200]}}
        self.assertIsNone(alert_episode(data,CAT,KEY,NOW,lambda _: {'items':{'1':{'h':[[1,1,40000]]}}}))
        self.assertIsNotNone(alert_episode(data,CAT,KEY,NOW,lambda _: {'items':{'1':{'h':[[int(NOW.timestamp())//3600,1,40000]]}}}))
    def test_weekly_monday(self):
        monday=dt.datetime(2026,12,21,14,tzinfo=UTC)
        self.assertEqual(key_for('weekly',monday),'2026-12-21')
        self.assertEqual(key_for('weekly',monday.replace(hour=12)),'2026-12-14')
if __name__=='__main__':unittest.main()
