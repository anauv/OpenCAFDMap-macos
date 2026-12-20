"""Regression tests for launcher updates (ocm/updater.py) in OpenLauncher for macOS: an install follows the newest
release of its own major version (CHANNEL) of this port (APP_REPO), never GitHub's "latest" release, and "Update
launcher" opens the exact release's download page. Definitions keep coming from upstream Open CAFD Map.

    python3 -m unittest discover -s tests -v

GitHub is never contacted and no browser opens: the release list is synthetic."""
import json
import os
import sys
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(HERE), "ocm"))
import updater as U  # noqa: E402


def gh(*rels):
    """A GitHub /releases answer: (tag, prerelease[, draft])."""
    return json.dumps([{"tag_name": t, "prerelease": p, "draft": bool(d[0]) if d else False} for t, p, *d in rels]).encode()


RELS = gh(("v2.0.0-rc.1", True), ("v1.1.0", False), ("v1.0.0", False), ("v1.2.0", False, True),
          ("v1.2.0-rc.1", True), ("not-a-tag", False))


class Sources(unittest.TestCase):
    def test_definitions_upstream_app_releases_here(self):
        self.assertEqual(U.source()[0], "shamair28/OpenCAFDMap")
        self.assertEqual(U.APP_REPO, "anauv/OpenCAFDMap-macos")
        urls = []
        with mock.patch.object(U, "_get", side_effect=lambda url, *a, **k: urls.append(url) or RELS):
            U.releases()
        self.assertIn(U.APP_REPO, urls[0])


class Channels(unittest.TestCase):
    def check(self, installed, answer=RELS, preview=False):
        with mock.patch.object(U, "_get", return_value=answer), \
             mock.patch.object(U, "launcher_installed", return_value=installed), \
             mock.patch.object(U, "is_preview", return_value=preview):
            return U.launcher_check()

    def test_stable_follows_its_major_only(self):
        # the v2 preview, the draft v1.2.0 and the v1 preview are ignored
        self.assertEqual(self.check("1.0.0"), ("1.0.0", "1.1.0", True))
        self.assertEqual(self.check("1.1.0"), ("1.1.0", "1.1.0", False))

    def test_preview_also_follows_previews(self):
        self.assertEqual(self.check("1.1.0-rc.1", preview=True), ("1.1.0-rc.1", "1.2.0-rc.1", True))

    def test_unreadable_answer_is_an_update_error(self):
        with mock.patch.object(U, "_get", return_value=b"{}"):
            with self.assertRaises(U.UpdateError):
                U.releases()


class Install(unittest.TestCase):
    def run_update(self, version, answer=RELS):
        with mock.patch.object(U, "_get", return_value=answer), \
             mock.patch.object(U, "launcher_blocker", return_value=None), \
             mock.patch("webbrowser.open") as wb:
            U.launcher_update(out=lambda *_: None, version=version)
        return wb.call_args.args[0]

    def test_opens_the_exact_release(self):
        base = f"https://github.com/{U.APP_REPO}/releases/tag/"
        self.assertEqual(self.run_update("1.1.0"), base + "v1.1.0")
        self.assertEqual(self.run_update("1.2.0-rc.1"), base + "v1.2.0-rc.1")
        self.assertEqual(self.run_update(None), base + "v1.1.0")    # default: newest v1, not "latest"

    def test_no_release_refuses(self):
        with self.assertRaises(U.UpdateError):
            self.run_update(None, answer=gh(("v2.0.0", False)))

    def test_bad_version_refused(self):
        with self.assertRaises(U.UpdateError):
            self.run_update("1.0.0;rm")


class GitClones(unittest.TestCase):
    def test_branches(self):
        with mock.patch.object(U, "_git", return_value=U.PREVIEW_BRANCH):
            self.assertEqual(U.git_target(), U.PREVIEW_BRANCH)
        with mock.patch.object(U, "_git", return_value="main"):
            self.assertEqual(U.git_target(), "main")
        with mock.patch.object(U, "_git", return_value="my-feature"):
            self.assertEqual(U.git_target(), "main")


if __name__ == "__main__":
    unittest.main()
