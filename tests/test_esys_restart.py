"""E-Sys restarts itself, and opens files with the Mac's editor and browser: esys/bin and ocm/esys_restart.py."""
import json
import os
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ocm"))
import esys             # noqa: E402
import esys_restart as r   # noqa: E402

BIN = os.path.join(ROOT, "esys", "bin")


class RestartTest(unittest.TestCase):
    def test_only_esys_own_restart(self):
        self.assertTrue(r.wanted(["/C", "..\\..\\E-Sys.bat"]))
        for args in ([], ["/C"], ["/C", "del", "x"], ["/C", "..\\other.bat"], ["/K", "..\\..\\E-Sys.bat"]):
            self.assertFalse(r.wanted(args), args)
        p = subprocess.run([os.path.join(BIN, "cmd"), "/C", "dir"], capture_output=True, text=True,
                           env=dict(os.environ, OCM_PYTHON=sys.executable))
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("only E-Sys's own restart", p.stderr)

    def test_waits_until_it_has_gone(self):
        p = subprocess.Popen(["/bin/sleep", "30"])
        self.addCleanup(p.wait)
        self.addCleanup(p.kill)
        self.assertFalse(r.wait_gone(p.pid, limit=0.2))
        p.kill()
        p.wait()
        self.assertTrue(r.wait_gone(p.pid, limit=5))
        self.assertTrue(r.wait_gone(1))

    def test_same_esys_and_psdzdata(self):
        started = {"esys_dir": "/a", "psdzdata_dir": "/b"}
        with mock.patch.object(r.config, "load", lambda: {"esys_dir": "/x", "psdzdata_dir": "/y", "series": "s"}), \
                mock.patch.dict(os.environ, OCM_STARTED=json.dumps(started)):
            self.assertEqual(r.settings(), dict(started, series="s"))

    def test_path_has_our_folders_once(self):
        with mock.patch.object(esys, "jre_dir", lambda d: "/jre"):
            with mock.patch.dict(os.environ, PATH="/usr/bin:/bin"):
                once = esys.env_for("/esys")["PATH"]
            with mock.patch.dict(os.environ, PATH=once):
                self.assertEqual(esys.env_for("/esys")["PATH"], once)


class OpenWithTest(unittest.TestCase):
    def overrides(self, props):
        with tempfile.TemporaryDirectory() as t:
            os.mkdir(os.path.join(t, "config"))
            with open(os.path.join(t, "config", "Esys.properties"), "w") as f:
                f.write(props)
            return esys.native_home_overrides({"esys_dir": t, "esys_data_dir": t, "psdzdata_dir": ""})

    def test_the_macs_own_unless_set(self):
        for props in ("", "Path.ExternalEditor=\nPath.Browser=\n", "Path.ExternalEditor=C\\:\\\\Windows\\\\notepad.exe\n"):
            o = self.overrides(props)
            self.assertEqual((o["Path.ExternalEditor"], o["Path.Browser"]), ("default-editor", "default-browser"))
        o = self.overrides("Path.ExternalEditor=/opt/homebrew/bin/code\n")
        self.assertNotIn("Path.ExternalEditor", o)
        self.assertIn("Path.Browser", o)

    def test_they_are_there(self):
        for name in ("hh", "cmd", "default-editor", "default-browser"):
            self.assertTrue(os.access(os.path.join(BIN, name), os.X_OK), name)


class LogFoldersTest(unittest.TestCase):
    XML = ('<?xml version="1.0" encoding="UTF-8"?>\r\n<logconfigs><logconfig><name>E-Sys Logs</name>'
           '<path>C:\\Data\\Logs</path><extension>*.log</extension></logconfig></logconfigs>')

    def setUp(self):
        t = tempfile.TemporaryDirectory()
        self.addCleanup(t.cleanup)
        os.mkdir(os.path.join(t.name, "config"))
        self.file = os.path.join(t.name, "config", "logconfigs.xml")
        self.user = os.path.join(t.name, "Esys", "logconfigs.xml")
        p = mock.patch.object(esys, "USER_ESYS", os.path.dirname(self.user))
        p.start()
        self.addCleanup(p.stop)
        self.cfg = {"esys_dir": t.name, "esys_data_dir": "/Users/x/E-Sys & Data", "psdzdata_dir": ""}
        self.write(self.file, self.XML)

    def write(self, path, text):
        with open(path, "w", encoding="utf-8", newline="") as f:
            f.write(text)

    def paths(self):
        return [e.text for e in ET.parse(self.user).iter("path")]

    def test_folder_on_this_mac(self):
        esys.write_log_folders(self.cfg)
        self.assertEqual(self.paths(), ["/Users/x/E-Sys & Data/Logs"])
        with mock.patch.object(esys.os, "makedirs"):
            self.assertEqual(esys.native_home_overrides(self.cfg)["config.type.logconfigs"], "user")
        self.cfg["esys_data_dir"] = "/Volumes/D"      # another data folder: written again
        esys.write_log_folders(self.cfg)
        self.assertEqual(self.paths(), ["/Volumes/D/Logs"])
        with open(self.file, newline="") as f:
            self.assertEqual(f.read(), self.XML)

    def test_what_esys_saved_stays(self):
        os.mkdir(os.path.dirname(self.user))
        self.write(self.user, "<logconfigs><logconfig><path>/mine</path></logconfig></logconfigs>")
        esys.write_log_folders(self.cfg)
        self.assertEqual(self.paths(), ["/mine"])

    def test_nothing_to_do_with_mac_folders(self):
        self.write(self.file, self.XML.replace("C:\\Data\\Logs", "/Users/x/Logs"))
        esys.write_log_folders(self.cfg)
        self.assertFalse(os.path.exists(self.user))
        self.assertNotIn("config.type.logconfigs", esys.native_home_overrides(self.cfg))


if __name__ == "__main__":
    unittest.main()
