"""E-Sys's help button: esys/bin/hh and ocm/esys_help.py."""
import os
import stat
import sys
import tempfile
import unittest
from unittest import mock

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(ROOT, "ocm"))
import esys          # noqa: E402
import esys_help as h   # noqa: E402

HHC = '''<UL>
<LI><OBJECT type="text/sitemap"><param name="Name" value="Einf\xfchrung"><param name="Local" value="intro.htm"></OBJECT>
<LI><OBJECT type="text/sitemap"><param name="Name" value="Editors &amp; Viewers"><param name="Local" value="ed.htm"></OBJECT>
<UL>
<LI><OBJECT type="text/sitemap"><param name="Name" value="VCM"><param name="Local" value="vcm_new.htm"></OBJECT>
</UL>
<LI><OBJECT type="text/sitemap"><param name="Name" value="End"><param name="Local" value="end.htm"></OBJECT>
</UL>'''
PAGE = '<html><body style="margin: 0px">\r\n<p>Pr\xfcfung</p></body></html>'


class HelpTest(unittest.TestCase):
    def setUp(self):
        self.t = tempfile.TemporaryDirectory()
        self.addCleanup(self.t.cleanup)
        self.src = os.path.join(self.t.name, "src")
        os.mkdir(self.src)
        for n in ("intro.htm", "ed.htm", "vcm_new.htm", "end.htm"):
            self.put(n, PAGE)
        self.put("E-SysEn.hhc", HHC)
        self.chm = os.path.join(self.t.name, "E-SysEn.chm")
        open(self.chm, "w").close()
        self.cache = os.path.join(self.t.name, "ws", "help")
        self.sz = os.path.join(self.t.name, "7zz")   # stands in for 7-Zip: "unpacks" src
        with open(self.sz, "w") as f:
            f.write(f'#!/bin/sh\necho x >> "{self.t.name}/runs"\nfor a in "$@"; do case $a in -o*) cp "{self.src}"/* "${{a#-o}}";; esac; done\n')
        os.chmod(self.sz, 0o755)
        p = mock.patch.object(h.installs, "seven_zip", lambda: self.sz)
        p.start()
        self.addCleanup(p.stop)

    def put(self, name, text):
        with open(os.path.join(self.src, name), "w", encoding="latin-1", newline="") as f:
            f.write(text)

    def page(self, topic=""):
        return h.page_for(self.chm + topic, self.cache)

    def test_split_target(self):
        self.assertEqual(h.split_target("../../help/E-SysEn.chm::/fsc.htm"), ("../../help/E-SysEn.chm", "fsc.htm"))
        self.assertEqual(h.split_target("..\\help\\E-Sys.chm"), ("../help/E-Sys.chm", ""))

    def test_contents(self):
        self.assertEqual(h.contents(HHC), [("Einf\xfchrung", "intro.htm", []),
                                           ("Editors & Viewers", "ed.htm", [("VCM", "vcm_new.htm", [])]),
                                           ("End", "end.htm", [])])

    def test_page_of_the_module_in_other_capitals(self):
        self.assertEqual(os.path.basename(self.page("::/VCM_New.htm")), "vcm_new.htm")

    def test_no_page_or_an_unknown_one_opens_the_first(self):
        self.assertEqual(os.path.basename(self.page()), "intro.htm")
        self.assertEqual(os.path.basename(self.page("::/gone.htm")), "intro.htm")

    def test_menu_and_untouched_text(self):
        with open(self.page("::/vcm_new.htm"), "rb") as f:
            b = f.read()
        self.assertIn(b'<a href="vcm_new.htm" class="here">VCM</a>', b)
        self.assertEqual(b.count(b"<details open>"), 1)
        self.assertIn(b"\r\n<p>Pr\xfcfung</p></main></body></html>", b)
        with open(self.page("::/end.htm"), "rb") as f:
            self.assertNotIn(b"<details open>", f.read())

    def test_unpacked_once(self):
        self.page()
        self.page("::/end.htm")
        with open(os.path.join(self.t.name, "runs")) as f:
            self.assertEqual(len(f.readlines()), 1)

    def test_failures_leave_nothing(self):
        for n in os.listdir(self.src):
            os.remove(os.path.join(self.src, n))
        with self.assertRaises(h.HelpError):
            self.page()
        self.assertEqual(os.listdir(self.cache), [])
        with self.assertRaises(h.HelpError):
            h.page_for(os.path.join(self.t.name, "none.chm"), self.cache)

    def test_our_own_tool_opens_the_first_page(self):
        logs = os.path.join(self.t.name, "ws", "logs")
        os.makedirs(logs)
        paths = mock.Mock(logs=logs, workspace=os.path.join(self.t.name, "ws"))
        with mock.patch.object(h.config, "Paths", lambda: paths), mock.patch.object(h, "show") as show, \
                mock.patch.object(h.signal, "signal"), mock.patch.object(sys, "argv", ["hh", self.chm + "::/end.htm"]):
            h.main()
            with open(os.path.join(logs, "open_tool.txt"), "w") as f:
                f.write("dtc")
            h.main()
        self.assertEqual([os.path.basename(c.args[0]) for c in show.call_args_list], ["end.htm", "intro.htm"])

    def test_on_esys_path(self):
        with mock.patch.object(esys, "jre_dir", lambda d: "/jre"), \
                mock.patch.object(esys.patches, "folder", lambda d: os.path.join(ROOT, "esys")):
            env = esys.env_for("/esys")
        hh = os.path.join(env["PATH"].split(os.pathsep)[1], "hh")
        self.assertTrue(os.stat(hh).st_mode & stat.S_IXUSR)
        self.assertEqual((env["OCM_PYTHON"], env["OCM_TOOLS"]), (sys.executable, os.path.join(ROOT, "ocm")))


if __name__ == "__main__":
    unittest.main()
