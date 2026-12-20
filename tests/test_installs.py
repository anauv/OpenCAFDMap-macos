"""E-Sys / psdzdata lists: release dates, data dates, the recommendation, importing folders, cheat codes."""
import os
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ocm"))
import cheats  # noqa: E402
import installs  # noqa: E402


def fake_esys(root, version, jar_year=None):
    d = os.path.join(root, f"E-Sys {version}")
    os.makedirs(os.path.join(d, "lib"))
    info = zipfile.ZipInfo("META-INF/MANIFEST.MF", date_time=(jar_year or 2020, 3, 1, 0, 0, 0))
    with zipfile.ZipFile(os.path.join(d, "lib", "esysGui.jar"), "w") as z:
        z.writestr(info, f"Manifest-Version: 1.0\nImplementation-Version: {version}\n")
    return d


def fake_psdz(root, isteps, complete=True):
    d = os.path.join(root, "psdzdata")
    os.makedirs(d, exist_ok=True)
    for s in isteps:
        os.makedirs(os.path.join(d, "mainseries", s[:4], s))
    if complete:
        os.makedirs(os.path.join(d, "swe", "cafd"))
    open(os.path.join(d, "PSdZData 4.62.21 Lite.ver"), "w").close()
    return d


class Installs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()

    def test_release_from_version_jar_and_table(self):
        self.assertEqual(installs.release("", "22.06")[1], "June 2022")
        d = fake_esys(self.tmp, "3.30.1", jar_year=2017)
        self.assertEqual(installs.release(d, "3.30.1")[1], "March 2017")      # jar date wins over the table
        y, label, approx = installs.release(os.path.join(self.tmp, "none"), "3.35.3")
        self.assertEqual((label, approx), ("about 2019", True))

    def test_data_date_and_recommendation(self):
        p = installs.psdz_entry(fake_psdz(self.tmp, ["F020_26_07_530_V_004", "G020_25_11_540_V_1"]))
        self.assertEqual((p["version"], p["kind"], p["until"], p["ok"]), ("4.62.21", "Lite", "July 2026", True))
        self.assertEqual(installs.recommended(p), "E-Sys 25.x or newer")
        e = lambda v: installs.esys_entry(fake_esys(self.tmp, v))  # noqa: E731
        self.assertEqual(installs.fit(e("25.10"), p), "good")
        self.assertEqual(installs.fit(e("24.03"), p), "ok")
        old = e("22.06")
        self.assertEqual(installs.fit(old, p), "old")
        text, level, better = installs.advice(old, p, [old, e("25.11")])
        self.assertIn("probably works better", text)
        self.assertEqual(better["name"], "E-Sys 25.11")

    def test_incomplete_psdz_blocks_launch(self):
        p = installs.psdz_entry(fake_psdz(self.tmp, [], complete=False))
        e = installs.esys_entry(fake_esys(self.tmp, "25.10"))
        self.assertFalse(p["ok"])
        self.assertEqual(installs.advice(e, p, [e])[1], "warn")

    def test_import_folder_and_exe_inside_it(self):
        d = fake_esys(self.tmp, "25.10")
        cfg = {}
        self.assertEqual(installs.import_source(cfg, os.path.dirname(d), out=lambda s: None), [d])
        open(os.path.join(d, "E-Sys.exe"), "w").close()
        self.assertEqual(installs.import_source(cfg, os.path.join(d, "E-Sys.exe"), out=lambda s: None), [d])
        self.assertEqual(cfg["esys_installs"], [d])
        installs.remove_esys(cfg, d)
        self.assertEqual(cfg["esys_installs"], [])
        self.assertIn(d, cfg["esys_hidden"])


class Cheats(unittest.TestCase):
    def test_community_sheets_load_and_search(self):
        codes = cheats.load({"cheat_sheets_dir": ""})
        self.assertGreater(len(codes), 500)
        hit = cheats.search(codes, "laptimer")
        self.assertTrue(hit and all("laptimer" in cheats.as_text(r).lower() for r in hit))
        self.assertTrue(all(r["ecu"] == "HU_NBT" for r in cheats.search(codes, "", "HU_NBT")))


if __name__ == "__main__":
    unittest.main()
