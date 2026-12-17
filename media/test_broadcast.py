import json, pathlib, tempfile, unittest, wave, struct
from broadcast import Presenter, caption_groups, caption_at, audio_levels, _page, composite

EP={"kind":"daily","type":"DAILY MARKET","date":"DEC 16, 2026","period":"24H • ENDS 13:00 UTC","house":"US • PVP HORDE","scenes":[]}
STORY={"title":"Major Rejuvenation Potion","label":"TOP GAINER","metric":"+116%","tone":"up","voice":"Potion rose 116 percent to four gold.","note":"Estimated sales/day: 185","before":19899,"after":42998,"before_label":"1g 98s 99c","after_label":"4g 29s 98c","spark":[19899,21000,50000,42998]}
class BroadcastTests(unittest.TestCase):
    def test_production_default_has_no_anchor(self):
        from unittest.mock import patch
        import render
        with patch.dict('os.environ',{},clear=True):
            self.assertEqual(render.template(),'broadcast-v2')
            self.assertFalse(render.uses_presenter())
        with patch.dict('os.environ',{'GOLDCANDLE_TEMPLATE':'classic'}), patch('render.render_classic',return_value={'template':'classic'}) as classic:
            self.assertEqual(render.render(EP,'unused.mp4')['template'],'classic')
            classic.assert_called_once()
        with patch.dict('os.environ',{'GOLDCANDLE_TEMPLATE':'nope'}):
            with self.assertRaises(ValueError):render.template()
    def test_calibrated_portrait_all_poses(self):
        a=Presenter()
        frames=[a.frame(i,0) for i in range(4)]
        self.assertEqual(frames[0].size,(846,564))
        self.assertNotEqual(frames[0].tobytes(),frames[3].tobytes())
    def test_captions_cover_exact_text(self):
        t="Potion rose one hundred percent to four gold and twenty silver today."
        groups=caption_groups(t,10)
        self.assertEqual(' '.join(x[2] for x in groups),t)
        self.assertAlmostEqual(groups[-1][1],10)
        self.assertEqual(caption_at(groups,12),'')
    def test_frame_shapes_all_episode_modes(self):
        host=Presenter()
        for kind in ("daily","weekly","alert","raid"):
            ep=dict(EP,kind=kind)
            for cta in (False,True):
                im=composite(_page(ep,STORY,0,2,.55,cta),host,2,0,"Potion rose 116 percent",ep)
                self.assertEqual(im.size,(1080,1920))
    def test_pcm_audio_levels_silence_and_speech(self):
        import shutil
        if not shutil.which("ffmpeg"):self.skipTest("FFmpeg not installed")
        with tempfile.TemporaryDirectory() as td:
            p=pathlib.Path(td)/"voice.wav"
            with wave.open(str(p),'wb') as w:
                w.setnchannels(1);w.setsampwidth(2);w.setframerate(12000)
                w.writeframes(b'\0\0'*6000+b''.join(struct.pack('<h',10000 if i%2 else -10000) for i in range(6000)))
            levels=audio_levels(p,1.5)
            self.assertEqual(levels[0],0);self.assertGreater(max(levels),0);self.assertEqual(levels[-1],0)
if __name__=='__main__':unittest.main()
