"""The cover (title frame) names the ruleset and faction from the show's house line (Kevin, Dec 22).
Run: python3 studio3d/test_cover_realm.py"""
import os, pathlib, sys, unittest
HERE = pathlib.Path(__file__).resolve().parent
sys.path.insert(0, str(HERE)); sys.path.insert(0, str(HERE.parent / "media"))
import title_frame as TF


class CoverRealm(unittest.TestCase):
    def test_house_lines(self):
        self.assertEqual([l for l, _ in TF.realm("US • PVP HORDE")], ["PvP", "Horde"])
        self.assertEqual([l for l, _ in TF.realm("US • PVP • HORDE, ALLIANCE, BLACKWATER")], ["PvP", "Horde", "Alliance"])
        self.assertEqual([l for l, _ in TF.realm("US • NORMAL ALLIANCE")], ["Normal", "Alliance"])
        self.assertEqual([l for l, _ in TF.realm("US • HARDCORE HORDE")], ["Hardcore", "Horde"])
        self.assertEqual(TF.realm(""), [])

    def test_switch_off(self):
        os.environ["GOLDCANDLE_COVER_REALM"] = "off"
        try: self.assertEqual(TF.realm("US • PVP HORDE"), [])
        finally: os.environ.pop("GOLDCANDLE_COVER_REALM", None)


if __name__ == "__main__":
    unittest.main()
