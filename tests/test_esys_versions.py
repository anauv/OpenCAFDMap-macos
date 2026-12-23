"""E-Sys 3.30 to 26: which Java starts it, and what each generation gets with it (ocm/esys.py)."""
import os
import struct
import sys
import tempfile
import unittest
import zipfile
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ocm"))
import config  # noqa: E402
import esys  # noqa: E402
import patches  # noqa: E402

BAT = "\r\n".join([                 # the form E-Sys's own E-Sys.bat has
    "@echo off", r"set JAVA_HOME=%~dp0jre", r"cd /D %~dp0lib\environment",
    r"set OPTION_ENDORSED=-Djava.endorsed.dirs=..\xml", "set OPTION_MEMORY=-Xmx1024m", r"set SP=%~dp0lib", "set CLASSPATH=",
    r"set CLASSPATH=%CLASSPATH%;%SP%/esysGui.jar", r"set CLASSPATH=%CLASSPATH%;%SP%/3rd-party\saxon.jar",
"start javaw %OPTION_ENDORSED% %OPTION_MEMORY% -splash:../splash.gif com.bmw.esys.gui.control.Framework", ""])


def fake_jre(root, name, version):
    d = os.path.join(root, name)
    os.makedirs(os.path.join(d, "bin"))
    with open(os.path.join(d, "bin", "java"), "w") as f:
        f.write("#!/bin/sh\n")
    os.chmod(os.path.join(d, "bin", "java"), 0o755)
    with open(os.path.join(d, "release"), "w") as f:
        f.write(f'JAVA_VERSION="{version}"\nMODULES="java.base javafx.swing"\n')
    return d


def fake_esys(root, version, java, props="Path.PsdzHome=\n"):
    d = os.path.join(root, f"E-Sys {version}")
    for sub in ("lib/environment", "lib/3rd-party", "lib/xml", "config"):
        os.makedirs(os.path.join(d, sub))
    with open(os.path.join(d, "config", "Esys.properties"), "w") as f:
        f.write(props)
    with open(os.path.join(d, "E-Sys.bat"), "w") as f:
        f.write(BAT)
    with zipfile.ZipFile(os.path.join(d, "lib", "esysGui.jar"), "w") as z:
        z.writestr("META-INF/MANIFEST.MF", f"Implementation-Version: {version}\n")
        z.writestr(esys.MAIN_CLASS.replace(".", "/") + ".class", b"\xca\xfe\xba\xbe" + struct.pack(">HH", 0, java + 44))
    return d


class EsysVersions(unittest.TestCase):
    def setUp(self):
        t = tempfile.TemporaryDirectory(prefix="esys versions ")      # with a space, like "Application Support"
        self.addCleanup(t.cleanup)
        self.root = os.path.realpath(t.name)
        self.j11, self.j17 = fake_jre(self.root, "jre", "11.0.33"), fake_jre(self.root, "jre17", "17.0.21")
        for p in (mock.patch.dict(os.environ, {"OCM_JAVA_HOME": self.j11, "OCM_JAVA17_HOME": self.j17}),
                  mock.patch.object(config, "load", return_value={}),
                  mock.patch.object(esys, "_mac_java_homes", return_value=[])):
            p.start()
            self.addCleanup(p.stop)
        for f in (esys.java_major, esys.home_major, esys.esys_version, esys.needs_javafx, patches.parts):
            f.cache_clear()

    def test_each_generation_gets_its_java(self):
        for version, java, home in (("3.30.0", 8, self.j11), ("3.38.2", 8, self.j11), ("3.39.0", 11, self.j11),
                                    ("25.10.03", 11, self.j11), ("26.10.01", 17, self.j17)):
            with self.subTest(version=version):
                d = fake_esys(self.root, version, java)
                self.assertEqual(esys.built_for(d), java)
                self.assertEqual(esys.jre_dir(d), home)
                self.assertEqual(esys.jre_problem(d), "")

    def test_without_java_17_e_sys_26_says_what_it_needs(self):
        d = fake_esys(self.root, "26.10.01", 17)
        with mock.patch.dict(os.environ, {"OCM_JAVA17_HOME": ""}):
            self.assertIn("needs Java 17", esys.jre_problem(d))

    def test_java_17_brings_its_own_javascript_runner(self):
        self.assertEqual(esys.nashorn(fake_esys(self.root, "22.06", 11)), ("jdk.nashorn.tools.Shell", []))
        d = fake_esys(self.root, "26.04.02", 17)
        main, jars = esys.nashorn(d)
        self.assertEqual(main, "org.openjdk.nashorn.tools.Shell")
        self.assertEqual(jars, [os.path.join(patches.folder(d), "lib", "nashorn", "*")])

    def test_e_sys_for_java_8_gets_what_java_11_lacks(self):
        with mock.patch.object(patches, "has", return_value=True):
            d = fake_esys(self.root, "3.36.2", 8)
            old, new = esys.launch_spec(d), esys.launch_spec(fake_esys(self.root, "3.40.2", 11))
        lib = os.path.join(patches.folder(d), "lib")
        self.assertIn(os.path.join(lib, "java8", "*"), old["classpath"])
        self.assertIn(f"--patch-module=jdk.unsupported={lib}/sun-misc.jar", old["vm_options"])
        self.assertFalse([c for c in new["classpath"] if "patches" in c])
        self.assertFalse([o for o in new["vm_options"] if o.startswith("--patch-module")])

    def test_endorsed_libraries_come_first(self):
        """Java 11 has no java.endorsed.dirs: E-Sys's own XML parser must still win from the others in lib."""
        d = fake_esys(self.root, "3.38.2", 8)
        spec = esys.launch_spec(d)
        self.assertEqual(spec["classpath"][0], os.path.join(d, "lib", "xml", "*"))
        self.assertEqual(spec["source"], "E-Sys.bat")
        self.assertIn(os.path.join(d, "lib", "3rd-party", "saxon.jar"), spec["classpath"])
        self.assertFalse([o for o in spec["vm_options"] if "endorsed" in o])

    def test_folder_with_spaces_stays_one_path(self):
        d = fake_esys(self.root, "22.06", 11)
        spec = esys.launch_spec(d)
        self.assertEqual((spec["source"], spec["cwd"]), ("E-Sys.bat", os.path.join(d, "lib", "environment")))
        self.assertTrue(all(c.startswith(d) for c in spec["classpath"]))


class PsdzdataLink(unittest.TestCase):
    """E-Sys up to 3.33 has no setting for the psdzdata folder: it looks in its data folder."""
    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        self.root = os.path.realpath(t.name)
        self.data = os.path.join(self.root, "data")
        os.makedirs(self.data)
        self.link = os.path.join(self.data, "psdzdata")

    def link_for(self, version, java, psdz, props="Path.Home=\n"):
        d = os.path.join(self.root, f"E-Sys {version}")
        if not os.path.isdir(d):
            fake_esys(self.root, version, java, props)
        os.makedirs(psdz, exist_ok=True)
        with mock.patch.object(config, "esys_home", return_value=self.data):
            esys.link_psdzdata({"esys_dir": d, "psdzdata_dir": psdz})

    def test_link_follows_the_chosen_data(self):
        a, b = os.path.join(self.root, "a", "psdzdata"), os.path.join(self.root, "b", "psdzdata")
        self.link_for("3.30.0", 8, a)
        self.assertEqual(os.path.realpath(self.link), a)
        self.link_for("3.30.0", 8, b)
        self.assertEqual(os.path.realpath(self.link), b)
        self.assertTrue(os.path.isdir(a))

    def test_newer_e_sys_needs_no_link(self):
        self.link_for("3.36.2", 8, os.path.join(self.root, "a", "psdzdata"), "Path.PsdzHome=\n")
        self.link_for("22.06", 11, os.path.join(self.root, "a", "psdzdata"))
        self.assertFalse(os.path.lexists(self.link))

    def test_a_folder_of_your_own_stays(self):
        os.makedirs(self.link)
        self.link_for("3.30.0", 8, os.path.join(self.root, "a", "psdzdata"))
        self.assertFalse(os.path.islink(self.link))


if __name__ == "__main__":
    unittest.main()
