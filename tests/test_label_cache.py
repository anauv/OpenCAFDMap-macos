"""Labels made ahead of time for every CAFD in a psdzdata (ocm/label_cache.py): what is made, when again, per psdzdata."""
import gzip
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ocm"))
import build_defdb  # noqa: E402
import esys  # noqa: E402
import label_cache as L  # noqa: E402
import runtime_defs  # noqa: E402

A1, A2, B1 = "CAFD_00001EF6_006_064_013", "CAFD_00001EF6_006_064_014", "CAFD_0000000F_005_022_006"


class Case(unittest.TestCase):
    """Two psdzdata, A (3 CAFDs) and B (1), and a workspace."""

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp = os.path.realpath(t.name)
        for ps, names in (("A", ("cafd_00001ef6.caf.006_064_013", "cafd_00001ef6.caf.006_064_014", "cafd_0000000f.caf.005_022_006",
                                 "x.txt")), ("B", ("cafd_0000000f.caf.005_022_006",))):
            cafd = os.path.join(self.tmp, ps, "psdzdata", "swe", "cafd")
            os.makedirs(cafd)
            for n in names:
                with open(os.path.join(cafd, n), "wb") as f:
                    f.write(b"12345")
        self.cfg = {"workspace": os.path.join(self.tmp, "ws"), "series": "G020", "cheat_sheets_dir": "", "esys_dir": self.tmp,
                    "psdzdata_dir": os.path.join(self.tmp, "A", "psdzdata")}
        self.P, self.B = L.for_psdz(None, self.cfg), L.for_psdz(os.path.join(self.tmp, "B", "psdzdata"), self.cfg)
        os.makedirs(self.P.logs)
        self.key = {"00001EF6": "k1", "0000000F": "k2"}
        listed = [{"path": P.psdzdata, "ok": True} for P in (self.B, self.P)]
        for p in (mock.patch.object(L, "keys", lambda _P: self.key.get), mock.patch.object(L.config, "load", lambda: dict(self.cfg)),
                  mock.patch("installs.psdz_list", lambda cfg: listed)):
            p.start()
            self.addCleanup(p.stop)

    def made(self, *tags, **more):
        for t in tags:
            os.makedirs(L.folder(self.P), exist_ok=True)
            with gzip.open(L.label_file(self.P, t), "wb") as f:
                f.write(b"<x/>")
        L.write_json(L.index_file(self.P), dict({"on": True, "made": {t: self.key[t[5:13]] for t in tags}, "failed": {}}, **more))


class Todo(Case):
    def test_everything_at_first(self):
        want, have, cloud, failed = L.todo(self.P)
        self.assertEqual((sorted(want), len(have), cloud, failed), (sorted([A1, A2, B1]), 3, 0, 0))
        self.assertEqual(want[A1][0], "cafd_00001ef6.caf.006_064_013")

    def test_only_what_is_missing(self):
        self.made(A1, B1)
        self.assertEqual(sorted(L.todo(self.P)[0]), [A2])

    def test_again_when_names_change_but_only_that_cafd(self):
        self.made(A1, A2, B1)
        self.assertEqual(L.todo(self.P)[0], {})
        self.key["00001EF6"] = "new"
        self.assertEqual(sorted(L.todo(self.P)[0]), [A1, A2])

    def test_a_deleted_file_is_made_again(self):
        self.made(A1, A2, B1)
        os.remove(L.label_file(self.P, B1))
        self.assertEqual(sorted(L.todo(self.P)[0]), [B1])

    def test_one_that_cant_be_read_isnt_tried_every_time(self):
        self.made(A1, A2, failed={B1: "k2"})
        self.assertEqual((L.todo(self.P)[0], L.todo(self.P)[3]), ({}, 1))
        self.assertEqual(sorted(L.todo(self.P, retry=True)[0]), [B1])

    def test_files_only_in_icloud_are_left_alone(self):
        real = os.scandir

        def scandir(d):
            for e in real(d):
                st = types.SimpleNamespace(st_size=5, st_flags=L.SF_DATALESS if "0000000f" in e.name else 0)
                yield types.SimpleNamespace(name=e.name, stat=lambda st=st: st)
        with mock.patch.object(L.os, "scandir", scandir):
            have, cloud = L.cafds(self.P)
        self.assertEqual((sorted(have), cloud), ([A1, A2], 1))

    def test_no_psdzdata(self):
        P = L.for_psdz(os.path.join(self.tmp, "gone"), self.cfg)
        self.assertEqual((L.status(P)["total"], L.status(P)["on"]), (0, False))
        L.turn_off(P)
        self.assertFalse(os.path.exists(P.psdzdata))

    def test_status(self):
        self.made(A1, failed={B1: "k2"})
        s = L.status(self.P)
        self.assertEqual((s["on"], s["total"], s["ready"], s["failed"]), (True, 3, 1, 1))
        self.assertGreater(s["bytes"], 0)


class PerPsdzdata(Case):
    """Each psdzdata has its own labels, in its own folder, and its own switch."""

    def test_own_folder_and_own_option_codes(self):
        self.assertEqual(L.folder(self.B), os.path.join(self.tmp, "B", "psdzdata", "OpenLauncher.nosync", "G020"))
        self.assertNotEqual(self.P.fafp, self.B.fafp)
        self.assertTrue(self.B.fafp.startswith(self.cfg["workspace"]))

    def test_switch(self):
        with mock.patch.object(L, "start", return_value=True) as start:
            L.turn_on(self.B)
        start.assert_called_once()
        self.assertEqual((L.is_on(self.P), L.is_on(self.B)), (False, True))
        self.assertEqual([L.ident(P) for P in L.all_on()], [L.ident(self.B)])
        L.set_on(self.P, True)
        self.assertEqual([L.ident(P) for P in L.all_on()], [L.ident(self.P), L.ident(self.B)])    # the chosen one first
        L.turn_off(self.B)
        self.assertEqual((L.is_on(self.P), L.is_on(self.B)), (True, False))

    def add(self, P):
        import backend
        with mock.patch("installs.import_psdz", return_value=[P.psdzdata]), mock.patch.object(L.config, "save"), \
                mock.patch.object(backend, "state", return_value={}), mock.patch.object(backend, "say") as say, \
                mock.patch("installs.psdz_entry", return_value={"name": "PSdZData"}):
            backend.main(["add-psdz", P.psdzdata])
        return [c.args[0] for c in say.call_args_list]

    def test_on_for_psdzdata_you_add(self):
        self.assertIn("in the background", self.add(self.B)[0])
        self.assertEqual((L.is_on(self.P), L.is_on(self.B)), (False, True))

    def test_adding_it_again_leaves_the_switch_alone(self):
        self.cfg["psdz_dirs"] = [self.B.psdzdata]
        self.assertEqual(self.add(self.B), [])
        self.assertFalse(L.is_on(self.B))

    def test_adding_works_when_its_folder_cant_be_written_to(self):
        os.chmod(self.B.psdzdata, 0o555)
        self.addCleanup(os.chmod, self.B.psdzdata, 0o755)
        self.assertIn("can't save the names", self.add(self.B)[0])

    def test_off_keeps_what_is_ready(self):
        self.made(A1, B1)
        L.turn_off(self.P)
        s = L.status(self.P)
        self.assertEqual((s["on"], s["ready"], s["total"]), (False, 2, 3))

    def test_off_stops_only_its_own_turn(self):
        L.set_on(self.P, True)
        L.set_on(self.B, True)
        L.write_json(L.progress_file(self.P), {"state": "running", "id": L.ident(self.P), "psdz": {}})
        with mock.patch.object(L, "running", return_value=True), mock.patch.object(L, "stop") as stop, \
                mock.patch.object(L, "start") as start:
            L.turn_off(self.B)
            stop.assert_not_called()
            L.set_on(self.B, True)
            L.turn_off(self.P)
            stop.assert_called_once()
            start.assert_called_once()        # goes on with B

    def test_delete_removes_only_ours(self):
        self.made(A1, B1)
        own = os.path.join(L.folder(self.P), "note.txt")
        open(own, "w").close()
        L.delete(self.P)
        self.assertEqual(os.listdir(L.folder(self.P)), ["note.txt"])
        os.remove(own)
        L.set_on(self.P, True)
        L.delete(self.P)
        self.assertEqual(sorted(os.listdir(self.P.psdzdata)), ["swe"])

    def test_folder_that_cant_be_written_to(self):
        os.chmod(self.P.psdzdata, 0o555)
        self.addCleanup(os.chmod, self.P.psdzdata, 0o755)
        with self.assertRaises(L.Failed):
            L.turn_on(self.P)


class Keys(unittest.TestCase):
    """The real key(): what it does and doesn't follow."""

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp = t.name

    def key(self, place, names=(), sheet=None):
        d = os.path.join(self.tmp, place)
        os.makedirs(os.path.join(d, "sheets"), exist_ok=True)
        ctx = os.path.join(d, "context.xml")
        with open(ctx, "w") as f:
            f.write("<fa/>")
        if sheet:
            with open(os.path.join(d, "sheets", "s.xml"), "w") as f:
                f.write(sheet)
        P = types.SimpleNamespace(cfg={"cheat_sheets_dir": os.path.join(d, "sheets"), "series": "G020"}, workspace=d, psdzdata=d)
        a = types.SimpleNamespace(series="G020", context=ctx, fafp="")
        with mock.patch.object(L, "args_for", return_value=a), mock.patch.object(build_defdb, "load_crits", return_value={1: "x"}), \
                mock.patch.object(build_defdb, "load_all_names", return_value=list(names)), \
                mock.patch.object(build_defdb, "refresh_ecus"):
            return L.keys(P)

    def test_the_same_wherever_openlauncher_is(self):
        self.assertEqual(self.key("one")("00001EF6"), self.key("two")("00001EF6"))

    def test_a_name_changes_only_its_own_cafd(self):
        a, b = self.key("a"), self.key("a", names=[("00001EF6", "3000", "MY_NAME")])
        self.assertNotEqual(a("00001EF6"), b("00001EF6"))
        self.assertEqual(a("0000000F"), b("0000000F"))

    def test_so_does_a_cheat_code(self):
        a, b = self.key("a"), self.key("a", sheet='<x><cafd id="00001EF6"><c/></cafd></x>')
        self.assertNotEqual(a("00001EF6"), b("00001EF6"))
        self.assertEqual(a("0000000F"), b("0000000F"))


class Groups(unittest.TestCase):
    def test_versions_of_a_cafd_stay_together(self):
        want = {f"CAFD_{i:08X}_001_000_{v:03d}": () for i in range(40) for v in range(30)}
        gs = L.groups(want)
        self.assertEqual(sorted(t for g in gs for t in g), sorted(want))
        seen = [{t[5:13] for t in g} for g in gs]
        self.assertEqual(sum(map(len, seen)), 40)
        self.assertTrue(all(len(g) <= L.GROUP for g in gs))

    def test_one_with_very_many_versions(self):
        gs = L.groups({f"CAFD_00000001_001_000_{v:03d}": () for v in range(L.GROUP + 20)})
        self.assertEqual([len(g) for g in gs], [L.GROUP + 20])
        self.assertEqual(L.groups({}), [])


class Run(Case):
    def run_with(self, group):
        with mock.patch.object(runtime_defs, "ensure_fafp"), mock.patch.object(L, "make_group", group), \
                mock.patch.object(L, "args_for"), mock.patch.object(L.os, "nice"), mock.patch.object(L.signal, "signal"), \
                mock.patch("builtins.print"):
            rc = L.run(self.P)
        return rc, L.read_json(L.progress_file(self.P))

    @staticmethod
    def good(P, n, tags, want, tmp, prog):
        return {t: want[t][2] for t in tags}, {}

    def test_only_what_is_on(self):
        L.set_on(self.P, True)

        def group(P, n, tags, want, tmp, prog):
            return {t: want[t][2] for t in tags if t != B1}, {t: want[t][2] for t in tags if t == B1}
        rc, p = self.run_with(group)
        self.assertEqual((rc, p["state"], list(p["psdz"])), (0, "done", [L.ident(self.P)]))
        self.assertEqual(p["psdz"][L.ident(self.P)], {"done": 2, "failed": 1, "total": 3, "problem": "", "at": mock.ANY})
        self.assertEqual(L.read_json(L.index_file(self.P)), {"on": True, "made": {A1: "k1", A2: "k1"}, "failed": {B1: "k2"}})
        self.assertFalse(os.path.exists(L.folder(self.B)))
        self.assertFalse(L.running(self.P))

    def test_share_of_everything_not_of_whats_left(self):
        self.made(A1)
        with mock.patch.object(L.Progress, "beat"):
            prog = L.Progress(self.P)
        prog.psdzdata(self.P, 1, 0, 3, 2)
        self.assertEqual(L.read_json(L.progress_file(self.P))["fraction"], 0.3333)
        prog.step(0, 1)
        prog.write()
        p = L.read_json(L.progress_file(self.P))
        self.assertEqual((p["fraction"], p["psdz"][L.ident(self.P)]["done"]), (0.6667, 1))

    def test_both_the_chosen_one_first(self):
        L.set_on(self.P, True)
        L.set_on(self.B, True)
        _, p = self.run_with(self.good)
        self.assertEqual(list(p["psdz"]), [L.ident(self.P), L.ident(self.B)])
        self.assertEqual(list(L.read_json(L.index_file(self.B))["made"]), [B1])

    def test_goes_on_with_what_changed_meanwhile(self):
        L.set_on(self.P, True)
        seen = []

        def group(P, n, tags, want, tmp, prog):
            seen.append((L.ident(P), sorted(tags)))
            L.set_on(self.B, True)
            for t in tags:
                with open(L.label_file(P, t), "wb"):
                    pass
            keys = {t: want[t][2] for t in tags}
            if len(seen) == 1:
                self.key["0000000F"] = "edited"
            return keys, {}
        self.run_with(group)
        self.assertEqual(seen, [(L.ident(self.P), sorted([A1, A2, B1])), (L.ident(self.P), [B1]), (L.ident(self.B), [B1])])

    def test_switched_off_meanwhile_stays_off(self):
        L.set_on(self.P, True)

        def group(P, *a):
            L.set_on(P, False)
            return self.good(P, *a)
        self.run_with(group)
        self.assertFalse(L.is_on(self.P))

    def test_a_problem_with_one_doesnt_stop_the_other(self):
        L.set_on(self.P, True)
        L.set_on(self.B, True)

        def group(P, *a):
            if L.ident(P) == L.ident(self.P):
                raise L.Failed("no PSdZ")
            return self.good(P, *a)
        rc, p = self.run_with(group)
        self.assertEqual((rc, p["state"], L.status(self.P)["problem"], L.status(self.B)["problem"]), (1, "failed", "no PSdZ", ""))
        self.assertEqual(p["psdz"][L.ident(self.B)]["done"], 1)

    def test_full_disk(self):
        L.set_on(self.P, True)
        with mock.patch.object(L.shutil, "disk_usage", return_value=types.SimpleNamespace(free=1000)):
            self.run_with(lambda *a: self.fail("nothing may be made"))
        self.assertIn("1 GB", L.status(self.P)["problem"])

    def test_one_at_a_time(self):
        held = L.lock(self.P)
        self.addCleanup(held.close)
        self.assertTrue(L.running(self.B))
        with mock.patch.object(L.subprocess, "Popen") as popen, mock.patch("builtins.print"):
            self.assertFalse(L.start(self.P))
            self.assertIsNone(L.run(self.P))
        popen.assert_not_called()


class Group(Case):
    def test_labels_are_kept_compressed(self):
        d = os.path.join(self.tmp, "job")
        os.makedirs(os.path.join(d, "dec"))
        L.set_on(self.B, True)

        def build(P, a, files, out_dir):
            with open(os.path.join(out_dir, B1 + ".xml"), "wb") as f:
                f.write(b"<new/>")
        with mock.patch.object(build_defdb, "cache_files", return_value=["x"]), mock.patch.object(L, "args_for"), \
                mock.patch.object(runtime_defs, "build", build), mock.patch("builtins.print"):
            L.build_group(self.B, d)
        with gzip.open(L.label_file(self.B, B1)) as f:
            self.assertEqual(f.read(), b"<new/>")
        self.assertEqual(sorted(os.listdir(L.folder(self.B))), [B1 + ".xml.gz", "index.json"])


SEPARATOR = r'"[^"]*\w\\\\\w'       # "psdzdata\\swe" in a script


class MacPaths(unittest.TestCase):
    def test_no_windows_separators_in_file_names(self):
        """new File(root, "psdzdata\\\\swe") finds nothing on a Mac: option codes were missing from the labels."""
        for name in os.listdir(os.path.join(ROOT, "esys")):
            if name.endswith(".js"):
                with open(os.path.join(ROOT, "esys", name), encoding="utf-8") as f:
                    for n, line in enumerate(f, 1):
                        if "File(" in line and not line.lstrip().startswith("//"):
                            self.assertNotRegex(line, SEPARATOR, f"{name}:{n}")


class Mapping(Case):
    """The option codes come from the psdzdata's own FA->FP mapping."""

    def setUp(self):
        super().setUp()
        for P, size in ((self.P, 1), (self.B, 2)):
            os.makedirs(os.path.join(P.psdzdata, "swe", "fafp"))
            with open(os.path.join(P.psdzdata, "swe", "fafp", "fafp.xml"), "wb") as f:
                f.write(b"x" * size)
        os.makedirs(os.path.join(self.tmp, "ws", "definitions", "G020"))
        self.a = types.SimpleNamespace(series="G020")

    def prepare(self, path, script=None):
        P = L.config.Paths(dict(self.cfg, psdzdata_dir=path))

        def run_script(_js, args, **_kw):
            open(args[2], "w").close()
        with mock.patch.object(esys, "run_script", script or run_script), mock.patch("builtins.print"), \
                mock.patch.object(runtime_defs, "build") as build, mock.patch.object(runtime_defs.B, "cache_files", return_value=["one"]):
            runtime_defs.prepare(P, self.a)
        fp = os.path.join(P.generated, "FP_G020.xml")
        open(fp, "w").close()
        return build.call_args_list

    def test_labels_made_without_it_or_with_another_are_made_again(self):
        again = [mock.call(mock.ANY, self.a, ["one"], write_fp=True)]
        self.assertEqual(self.prepare(self.P.psdzdata), again)
        self.assertEqual(self.prepare(self.P.psdzdata), [])
        self.assertEqual(self.prepare(self.B.psdzdata), again)       # another psdzdata chosen
        self.assertEqual(self.prepare(self.P.psdzdata), again)

    def test_what_there_was_stays_when_it_cant_be_read(self):
        self.prepare(self.P.psdzdata)
        self.assertEqual(self.prepare(self.B.psdzdata, script=lambda *a, **k: None), [])
        self.assertTrue(os.path.exists(L.config.Paths(self.cfg).fafp))


class Launch(unittest.TestCase):
    def test_headless_scripts_write_no_psdz_log(self):
        with open(os.path.join(ROOT, "esys", "headless-log4j.properties"), encoding="utf-8") as f:
            self.assertIn("log4j.rootLogger=OFF", f.read())
        self.assertIn("urllib", dir(esys))


if __name__ == "__main__":
    unittest.main()
