"""macOS E-Sys Patches (ocm/patches.py): what each E-Sys version gets, and that your own settings stay yours."""
import json
import os
import shutil
import struct
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ocm"))
import config  # noqa: E402
import esys  # noqa: E402
import installs  # noqa: E402
import patches  # noqa: E402

LIBS = ("lib/flatlaf.jar", "lib/sun-misc.jar", "lib/execution-script.jar", "lib/java8/windows-look.jar",
        "lib/java8/jakarta.activation-1.2.2.jar", "lib/nashorn/nashorn-core-15.7.jar", "lib/nashorn/asm-9.7.1.jar")


def read(*p):
    with open(os.path.join(*p), encoding="utf-8") as f:
        return f.read()


def write(text, *p):
    os.makedirs(os.path.dirname(os.path.join(*p)), exist_ok=True)
    with open(os.path.join(*p), "w", encoding="utf-8") as f:
        f.write(text)


def system_class(field, access):
    """Like E-Sys's SystemUtils: a long in its constants (which counts for two), an interface and two fields."""
    texts = [b"SystemUtils", b"config", b"doc", b"E-Sys.bat", b"unins000.exe", b"other", field, b"Note"]
    pool = b"\x05" + bytes(8) + b"".join(b"\x01" + struct.pack(">H", len(t)) + t for t in texts) + b"\x08\x00\x07"
    fields = [struct.pack(">4H", 0x1a, 8, 1, 0), struct.pack(">4H", access, 9, 1, 1) + struct.pack(">HI", 10, 3) + b"abc"]
    return (b"\xca\xfe\xba\xbe" + struct.pack(">3H", 0, 55, 3 + len(texts) + 1) + pool + struct.pack(">5H", 1, 1, 1, 1, 1)
            + struct.pack(">H", len(fields)) + b"".join(fields) + bytes(4))


class Case(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.tmp = os.path.realpath(t.name)
        self.src = os.path.join(self.tmp, "app", "esys")            # what macos/build_app.sh has when it packs
        shutil.copytree(os.path.join(ROOT, "esys"), self.src, ignore=shutil.ignore_patterns("lib", ".DS_Store"))
        for n in LIBS:
            write(n, self.src, n)
        self.pack = os.path.join(self.tmp, "app", patches.NAME + ".zip")
        patches.pack(self.pack, self.src)
        self.logs = os.path.join(self.tmp, "ws", "logs")
        os.makedirs(self.logs)
        for p in (mock.patch.object(patches, "PACK", self.pack), mock.patch.object(patches, "ELSEWHERE", os.path.join(self.tmp, "else")),
                  mock.patch.object(installs, "ESYS_STORE", os.path.join(self.tmp, "store")),
                  mock.patch.object(installs, "_running_args", lambda: self.running),
                  mock.patch.object(esys, "USER_ESYS", os.path.join(self.tmp, "home", "Esys")),
                  mock.patch.object(config, "Paths", return_value=mock.Mock(logs=self.logs))):
            p.start()
            self.addCleanup(p.stop)
        self.running = ""
        self.forget()
        self.addCleanup(self.forget)

    def forget(self):
        for f in (patches._content, patches.parts, patches.made, esys.built_for, esys.esys_version):
            f.cache_clear()

    def esys(self, version, java, script=False, where="store", system=None):
        d = os.path.join(self.tmp, where, f"E-Sys {version}")
        os.makedirs(os.path.join(d, "lib"))
        with zipfile.ZipFile(os.path.join(d, "lib", "esysGui.jar"), "w") as z:
            z.writestr("META-INF/MANIFEST.MF", f"Implementation-Version: {version}\n")
            z.writestr(esys.MAIN_CLASS.replace(".", "/") + ".class", b"\xca\xfe\xba\xbe" + struct.pack(">HH", 0, java + 44))
        with zipfile.ZipFile(os.path.join(d, "lib", "esysCore.jar"), "w") as z:
            z.writestr(patches.SCRIPT_CLASS if script else "x", b"")
            if system:
                z.writestr(patches.SYSTEM_CLASS, system)
        return d

    def files(self, d):
        f = patches.folder(d)
        return {os.path.relpath(os.path.join(r, n), f) for r, _, ns in os.walk(f) for n in ns}


class PerVersion(Case):
    def test_every_version_gets_the_theme_and_only_the_java_parts_it_needs(self):
        java8, java17 = {n for n in LIBS if "java8" in n or "misc" in n}, {n for n in LIBS if "nashorn" in n}
        script = {"lib/execution-script.jar"}
        for version, java, has, want in (("3.30.0", 8, False, java8), ("3.39.0", 11, False, set()), ("22.10", 11, False, set()),
                                         ("23.04", 11, True, script), ("26.10.01", 17, True, script | java17)):
            with self.subTest(version=version):
                d = self.esys(version, java, has)
                self.assertTrue(patches.unpack(d))
                got = self.files(d)
                self.assertLessEqual({"look.js", "macos.js", "values.js", "bootstrap.js", "bin/cmd", "lib/flatlaf.jar"}, got)
                self.assertEqual(got & set(LIBS), want | {"lib/flatlaf.jar"})
                self.assertTrue(os.access(patches.path(d, "bin", "cmd"), os.X_OK))
                info = json.loads(read(patches.path(d, "patches.json")))
                self.assertEqual((info["name"], info["esys"]), ("macOS E-Sys Patches", version))
                self.assertFalse(patches.unpack(d))                    # they're there: nothing to do
                self.assertEqual(os.listdir(os.path.join(d, "OpenLauncher")), ["patches"])    # nothing left behind

    def test_closing_saves_your_settings_from_25_10_on(self):
        old = system_class(b"CURRENT_OS", 0x1a)                         # private static final
        d = self.esys("25.10.03", 11, True, system=old)
        patches.unpack(d)
        with zipfile.ZipFile(patches.path(d, patches.SYSTEM_JAR)) as z:
            new = z.read(patches.SYSTEM_CLASS)
        want = old.replace(b"\x01\x00\x0cunins000.exe", b"\x01\x00\x03lib").replace(b"\x01\x00\x09E-Sys.bat", b"\x01\x00\x03lib")
        self.assertEqual(new, want.replace(struct.pack(">4H", 0x1a, 9, 1, 1), struct.pack(">4H", 0x0a, 9, 1, 1)))
        with zipfile.ZipFile(os.path.join(d, "lib", "esysCore.jar")) as z:
            self.assertEqual(z.read(patches.SYSTEM_CLASS), old)         # BMW's own stays as it is
        os.remove(patches.path(d, patches.SYSTEM_JAR))
        self.assertTrue(patches.unpack(d))
        for version, data in (("24.06", system_class(b"currentOS", 0x0a)), ("24.04", b"no class at all")):
            d = self.esys(version, 11, True, system=data)
            patches.unpack(d)
            self.assertNotIn(patches.SYSTEM_JAR, self.files(d))

    def test_new_ones_replace_the_old_and_leave_your_settings(self):
        d = self.esys("22.06", 11)
        patches.unpack(d)
        write("Coding", d, "OpenLauncher", "settings", "favorites.txt")
        write("old", patches.path(d, "gone.js"))
        write("// newer", self.src, "look.js")
        patches.pack(self.pack, self.src)
        self.forget()
        self.running = f"/jre/bin/java -cp {d}/lib/esysGui.jar"        # open: later
        patches.refresh({})
        self.assertFalse(patches.current(d))
        self.running = ""
        patches.refresh({})
        self.assertEqual(read(patches.path(d, "look.js")), "// newer")
        self.assertNotIn("gone.js", self.files(d))
        self.assertEqual(read(d, "OpenLauncher", "settings", "favorites.txt"), "Coding")

    def test_a_missing_file_comes_back(self):
        d = self.esys("22.06", 11)
        patches.unpack(d)
        os.remove(patches.path(d, "values.js"))
        self.assertTrue(patches.unpack(d))
        self.assertTrue(os.path.isfile(patches.path(d, "values.js")))

    def test_nothing_goes_into_an_e_sys_elsewhere(self):
        d = self.esys("22.06", 11, where="windows")
        before = sorted(os.listdir(d))
        patches.unpack(d)
        self.assertEqual(sorted(os.listdir(d)), before)
        self.assertIn("look.js", self.files(d))
        self.assertEqual(esys.user_folder({"esys_dir": d}), esys.USER_ESYS)

    def test_the_apps_copy_only_keeps_what_isnt_packed(self):
        with mock.patch("builtins.print"):
            patches.main(["pack", self.pack, self.src])
        left = {os.path.relpath(os.path.join(r, n), self.src) for r, _, ns in os.walk(self.src) for n in ns}
        self.assertLessEqual({"decrypt.js", "compat.js", "headless-log4j.properties"}, left)
        self.assertFalse(left & (set(LIBS) | {"look.js", "bootstrap.js", "bin/cmd"}))
        self.forget()
        d = self.esys("23.04", 11, True)
        patches.unpack(d)
        self.assertIn("look.js", self.files(d))

    def test_a_build_without_a_library_stops(self):
        os.remove(os.path.join(self.src, "lib", "execution-script.jar"))
        with self.assertRaisesRegex(SystemExit, "script"):
            patches.main(["pack", self.pack, self.src])


class YourSettings(Case):
    def test_an_e_sys_from_before_starts_with_what_was_shared(self):
        d = self.esys("22.06", 11)
        cfg = {"esys_dir": d}
        write("Coding", self.logs, "favorites.txt")
        write("not a setting", self.logs, "agent.log")
        write("frame_width=1200", esys.USER_ESYS, "EsysUser.properties")
        write(esys.LOGCONFIGS_MARK, esys.USER_ESYS, "logconfigs.xml")
        esys.prepare_own(cfg)
        s = esys.settings_folder(d)
        self.assertEqual(s, os.path.join(d, "OpenLauncher", "settings"))
        self.assertEqual(sorted(os.listdir(s)), ["Esys", "favorites.txt"])
        self.assertEqual(os.listdir(os.path.join(s, "Esys")), ["EsysUser.properties"])    # Log-Viewer: made per E-Sys
        self.assertTrue(os.path.isfile(os.path.join(self.logs, "favorites.txt")))         # copied, not moved
        write("Coding\nFDLEditor", s, "favorites.txt")
        esys.prepare_own(cfg)                                                             # only the first time
        self.assertEqual(read(s, "favorites.txt"), "Coding\nFDLEditor")

    def test_each_e_sys_has_its_own(self):
        a, b = self.esys("22.06", 11), self.esys("26.10.01", 17)
        for d in (a, b):
            esys.prepare_own({"esys_dir": d})
        self.assertNotEqual(esys.user_folder({"esys_dir": a}), esys.user_folder({"esys_dir": b}))
        self.assertTrue(os.path.isdir(esys.user_folder({"esys_dir": b})))


if __name__ == "__main__":
    unittest.main()
