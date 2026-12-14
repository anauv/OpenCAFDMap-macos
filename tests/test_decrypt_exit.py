"""Build definitions keeps what decrypt.js decrypted when only some files failed (exit 3); other failures stop."""
import os
import sys
import tempfile
import types
import unittest
from unittest import mock

sys.path.insert(0, os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "ocm"))
import esys  # noqa: E402
import pipeline  # noqa: E402


class DecryptExit(unittest.TestCase):
    def _decrypt(self, rc):
        with tempfile.TemporaryDirectory() as d:
            P = types.SimpleNamespace(cfg={"series": "G020"}, logs=os.path.join(d, "logs"), cache=d, fafp="")
            lines = []
            with mock.patch.object(esys, "run_script", return_value=rc):
                pipeline.decrypt(P, lines.append)
            return lines

    def test_all_decrypted(self):
        self.assertEqual(len(self._decrypt(0)), 1)

    def test_some_files_failed_keeps_the_rest(self):
        lines = self._decrypt(esys.DECRYPT_SOME_FAILED)
        self.assertTrue(any(ln.startswith("Some CAFD files could not be decrypted") for ln in lines))

    def test_other_failures_stop(self):
        for rc in (1, 102):          # 1: an exception decrypt.js raises; 102: Nashorn's runtime error exit
            with self.assertRaises(pipeline.StepFailed):
                self._decrypt(rc)


if __name__ == "__main__":
    unittest.main()
