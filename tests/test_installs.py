"""E-Sys / psdzdata lists: release dates, data dates, the recommendation, importing folders, cheat codes."""
import os
import shutil
import sys
import tempfile
import unittest
import zipfile

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ocm"))
import cheats  # noqa: E402
import installs  # noqa: E402


def fake_esys(root, version, jar_year=None):
    d = os.path.join(root, f"E-Sys {version}")
    for sub in ("lib/PsdZ", "lib/3rd-party", "config"):
        os.makedirs(os.path.join(d, sub))
    open(os.path.join(d, "config", "Esys.properties"), "w").close()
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
        os.makedirs(os.path.join(d, "mapping"))
        open(os.path.join(d, "swe", "cafd", "cafd_00000794.caf.004_001_002"), "w").close()
    open(os.path.join(d, "PSdZData 4.62.21 Lite.ver"), "w").close()
    return d


class Installs(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp()
        installs.ESYS_STORE = os.path.join(self.tmp, "store", "E-Sys")
        installs.PSDZ_STORE = os.path.join(self.tmp, "store", "psdzdata")
        installs.OLD_STORES = (os.path.join(self.tmp, "old", "E-Sys"), os.path.join(self.tmp, "old", "psdzdata"))
        installs.VOLUMES = os.path.join(self.tmp, "Volumes")
        os.makedirs(installs.VOLUMES)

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

    def test_import_copies_e_sys_into_its_own_folder(self):
        d = fake_esys(os.path.join(self.tmp, "src"), "25.10")
        open(os.path.join(d, "E-Sys.exe"), "w").close()
        cfg = {}
        (copy,) = installs.import_source(cfg, os.path.join(d, "E-Sys.exe"), out=lambda s: None)
        self.assertEqual(copy, os.path.join(installs.ESYS_STORE, "E-Sys 25.10"))
        self.assertTrue(installs.esys_entry(copy)["managed"])
        own = os.path.join(copy, "OpenLauncher")
        self.assertTrue(os.path.isfile(os.path.join(own, "patches", "look.js")))
        with open(os.path.join(own, "settings", "favorites.txt"), "w") as f:
            f.write("Coding")
        self.assertEqual(installs.import_source(cfg, d, out=lambda s: None), [copy])     # same version: no 2nd copy
        installs.remove_esys(cfg, copy)
        self.assertIn(copy, cfg["esys_hidden"])
        zipped = shutil.make_archive(os.path.join(self.tmp, "again"), "zip", os.path.dirname(d))
        self.assertEqual(installs.import_source(cfg, zipped, out=lambda s: None), [copy])   # nor from an archive
        self.assertNotIn(copy, cfg["esys_hidden"])                                          # and it's back in the list
        with open(os.path.join(own, "settings", "favorites.txt")) as f:
            self.assertEqual(f.read(), "Coding")
        self.assertEqual(os.listdir(installs.ESYS_STORE), ["E-Sys 25.10"])

    def test_incomplete_e_sys_and_psdzdata_are_refused(self):
        d = fake_esys(self.tmp, "25.10")
        os.remove(os.path.join(d, "config", "Esys.properties"))
        with self.assertRaisesRegex(installs.ImportFailed, "config/Esys.properties"):
            installs.import_source({}, d, out=lambda s: None)
        p = fake_psdz(os.path.join(self.tmp, "p"), ["F020_26_07_530_V_004"])
        os.rmdir(os.path.join(p, "mapping"))
        with self.assertRaisesRegex(installs.ImportFailed, "mapping/"):
            installs.add_psdz({}, p)
        with self.assertRaisesRegex(installs.ImportFailed, "No psdzdata"):
            installs.add_psdz({}, self.tmp + "/nothing-here" if os.makedirs(self.tmp + "/nothing-here") is None else "")

    def test_psdzdata_from_a_zip_goes_into_its_own_folder(self):
        p = fake_psdz(os.path.join(self.tmp, "z"), ["F020_26_07_530_V_004"])
        z = os.path.join(self.tmp, "psdz.zip")
        with zipfile.ZipFile(z, "w") as zf:
            for root, dirs, files in os.walk(os.path.dirname(p)):
                for n in files + dirs:
                    full = os.path.join(root, n)
                    zf.write(full, os.path.relpath(full, os.path.dirname(p)))
        cfg = {}
        (dest,) = installs.import_psdz(cfg, z, out=lambda s: None)
        self.assertEqual(dest, os.path.join(installs.PSDZ_STORE, "PSdZData 4.62.21 Lite"))
        self.assertTrue(installs.psdz_entry(dest)["ok"])
        self.assertIn(dest, cfg["psdz_dirs"])


    def test_psdzdata_folder_is_copied_to_the_drive_you_pick(self):
        p = fake_psdz(os.path.join(self.tmp, "icloud"), ["F020_26_07_530_V_004"])
        cfg = {"psdzdata_dir": p, "psdz_dirs": [p]}
        lines = []
        (dest,) = installs.import_psdz(cfg, p, out=lines.append)
        self.assertEqual(dest, os.path.join(installs.PSDZ_STORE, "PSdZData 4.62.21 Lite"))
        self.assertTrue(os.path.isfile(os.path.join(dest, "swe", "cafd", "cafd_00000794.caf.004_001_002")))
        self.assertTrue(os.path.isdir(p))                                     # the original stays
        self.assertEqual((cfg["psdzdata_dir"], cfg["psdz_dirs"]), (dest, [dest]))
        self.assertTrue(installs.psdz_entry(dest)["managed"])
        self.assertEqual(installs.import_psdz(cfg, dest, out=lines.append), [dest])   # already there: no copy
        self.assertEqual([e["path"] for e in installs.psdz_list(cfg)], [dest])
        # an external drive (a folder in VOLUMES on another device can't be faked: use the store path directly)
        sd = os.path.join(installs.VOLUMES, "SD", installs.STORE_NAME, "psdzdata")
        os.makedirs(os.path.dirname(os.path.dirname(sd)))
        (on_sd,) = installs.import_psdz({}, p, out=lines.append, store=sd)
        self.assertEqual(on_sd, os.path.join(sd, "PSdZData 4.62.21 Lite"))
        self.assertTrue(installs.is_psdz_store_path(on_sd))
        with self.assertRaisesRegex(installs.ImportFailed, "isn't connected"):
            installs.import_psdz({}, p, out=lines.append, store=os.path.join(installs.VOLUMES, "Gone", "OpenLauncher", "psdzdata"))
        self.assertEqual(installs.drives()[0]["name"], "This Mac")

    def test_earlier_imports_move_to_the_new_folder(self):
        old_e = fake_esys(installs.OLD_STORES[0], "22.06")
        old_p = os.path.join(installs.OLD_STORES[1], "PSdZData 4.62.21 Lite")
        os.makedirs(old_p)
        cfg = {"esys_dir": old_e, "esys_installs": [old_e], "psdzdata_dir": old_p + "/", "psdz_dirs": ["/elsewhere"]}
        self.assertTrue(installs.migrate(cfg))
        new_e = os.path.join(installs.ESYS_STORE, "E-Sys 22.06")
        self.assertEqual((cfg["esys_dir"], cfg["esys_installs"]), (new_e, [new_e]))
        self.assertEqual(cfg["psdzdata_dir"], os.path.join(installs.PSDZ_STORE, "PSdZData 4.62.21 Lite") + "/")
        self.assertEqual(cfg["psdz_dirs"], ["/elsewhere"])
        self.assertTrue(installs.esys_entry(new_e)["ok"])
        self.assertFalse(os.path.exists(installs.OLD_STORES[0]))
        self.assertFalse(installs.migrate(cfg))


class Cheats(unittest.TestCase):
    def test_community_sheets_load_and_search(self):
        codes = cheats.load({"cheat_sheets_dir": tempfile.mkdtemp()})
        self.assertGreater(len(codes), 500)
        hit = cheats.search(codes, "laptimer")
        self.assertTrue(hit and all("laptimer" in cheats.as_text(r).lower() for r in hit))
        self.assertTrue(all(r["ecu"] == "HU_NBT" for r in cheats.search(codes, "", "HU_NBT")))


class OwnCheats(unittest.TestCase):
    def setUp(self):
        self.cfg = {"cheat_sheets_dir": tempfile.mkdtemp()}
        self.code = {"d": "Angel Eyes 100%", "ecu": "FEM_BODY", "cafd": "794", "series": "F020,F030",
                     "raw": [{"group": "3062", "start": "68", "end": "", "mask": "11111111", "value": "64"}]}

    def mine(self):
        return [c for c in cheats.load(self.cfg) if c["mine"]]

    def test_community_sheets_are_copied_into_your_folder(self):
        cheats.load(self.cfg)
        names = sorted(os.listdir(self.cfg["cheat_sheets_dir"]))
        self.assertEqual(names, sorted(os.path.basename(f) for f in cheats.community_sheets()))
        os.remove(os.path.join(self.cfg["cheat_sheets_dir"], names[0]))
        cheats.load(self.cfg)                                   # a sheet you deleted isn't copied again
        self.assertNotIn(names[0], os.listdir(self.cfg["cheat_sheets_dir"]))
        self.assertEqual(cheats.restore(self.cfg), 1)
        self.assertIn(names[0], os.listdir(self.cfg["cheat_sheets_dir"]))

    def test_add_edit_delete_own_code(self):
        cid = cheats.save(self.cfg, self.code)
        (c,) = self.mine()
        self.assertEqual((c["id"], c["cafd"], c["series"]), (cid, "00000794", "F020, F030"))
        self.assertEqual(c["raw"][0]["mask"], "11111111b")
        self.assertEqual(c["raw"][0]["end"], "68")
        cid2 = cheats.save(self.cfg, dict(self.code, d="Angel Eyes 50%"), replaces=cid)
        self.assertEqual([c["d"] for c in self.mine()], ["Angel Eyes 50%"])
        cheats.delete(self.cfg, cid2)
        self.assertEqual(self.mine(), [])

    def test_editing_a_community_code_changes_its_sheet(self):
        orig = cheats.search(cheats.load(self.cfg), "laptimer")[0]
        path = os.path.join(self.cfg["cheat_sheets_dir"], orig["sheet"] + ".xml")
        new_id = cheats.save(self.cfg, {"d": orig["d"] + " v2", "ecu": orig["ecu"], "cafd": orig["cafd"],
                                        "series": orig["series"], "raw": orig["raw"]}, replaces=orig["id"])
        codes = {c["id"]: c for c in cheats.load(self.cfg)}
        self.assertNotIn(orig["id"], codes)
        self.assertEqual((codes[new_id]["d"], codes[new_id]["sheet"]), (orig["d"] + " v2", orig["sheet"]))
        self.assertIn(" v2", open(path, encoding="utf-8").read())
        self.assertEqual(self.mine(), [])
        cheats.delete(self.cfg, new_id)
        self.assertNotIn(" v2", open(path, encoding="utf-8").read())

    def test_bad_input_says_what_to_fix(self):
        with self.assertRaisesRegex(ValueError, "mask"):
            cheats.save(self.cfg, dict(self.code, raw=[dict(self.code["raw"][0], mask="1111")]))
        with self.assertRaisesRegex(ValueError, "value"):
            cheats.save(self.cfg, dict(self.code, raw=[]))

    def test_import_sheet(self):
        src = os.path.join(tempfile.mkdtemp(), "Extra.xml")
        with open(src, "w") as f:
            f.write('<FDL><!-- sample --><cafd id="00000A3F" name="IHKA"><code description="AC Memory xyz"><group id="3002">'
                    '<function start="0" end="0" mask="00000010b">Aktiv</function></group></code></cafd></FDL>')
        self.assertEqual(cheats.import_sheet(self.cfg, src), 1)
        self.assertTrue(any(c["d"] == "AC Memory xyz" and c["sheet"] == "Extra" for c in cheats.load(self.cfg)))
        with open(src, "w") as f:
            f.write("<other/>")
        with self.assertRaisesRegex(ValueError, "FDL"):
            cheats.import_sheet(self.cfg, src)


if __name__ == "__main__":
    unittest.main()
