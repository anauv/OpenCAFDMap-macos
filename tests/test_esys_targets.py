"""Chassis, main series and E-Sys connection targets (ocm/esys_targets.py, issue #15), read from data/fa."""
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "ocm"))
import esys_targets as T  # noqa: E402


@unittest.skipUnless(T.CHASSIS_TARGET, "data/fa tables not present")
class ConnectionTargets(unittest.TestCase):
    def test_f8x_connect_as_f020_but_are_main_series_f030(self):
        for chassis in ("F20", "F30", "F36", "F80", "F82", "F83", "F87"):
            with self.subTest(chassis=chassis):
                self.assertEqual(T.CHASSIS_TARGET[chassis], "F020")
        for chassis in ("F80", "F82", "F83"):
            self.assertIn(chassis, T.SERIES_CHASSIS["F030"])
        self.assertIn("F87", T.SERIES_CHASSIS["F020"])
        self.assertEqual(T.target_label("F020"), "F020 (F20)")

    def test_lookup_names_both_codes(self):
        """Settings' chassis lookup says which code goes where: they look alike (F82) or not at all (G20)."""
        f82, g20 = T.explain("F82"), T.explain("G20")
        self.assertIn("Main series (setting above): F030", f82)
        self.assertIn("E-Sys connection target: F020 (F20)", f82)
        self.assertIn("Main series (setting above): G020", g20)
        self.assertIn("E-Sys connection target: S18A", g20)
        self.assertEqual(T.CHASSIS_SERIES["F87"], "F020")      # the M2 really is main series F020
        self.assertEqual(T.explain("XYZ"), "Not in psdzdata's tables")

    def test_targets_span_main_series(self):
        for chassis, target in (("F15", "F025"), ("F45", "F056"), ("F97", "S15A"), ("G08", "S15C"),
                                ("G06", "S18A"), ("G82", "S18A"), ("G87", "S18A"), ("G70", "G070")):
            with self.subTest(chassis=chassis):
                self.assertEqual(T.CHASSIS_TARGET[chassis], target)

    def test_only_targets_psdzdata_ships(self):
        # ISTA-only groups (E-series, MINI R56, old motorcycles) and chassis that don't exist are left out
        for chassis in ("E90", "R56", "F88"):
            self.assertNotIn(chassis, T.CHASSIS_TARGET)
        self.assertEqual(T.CHASSIS_TARGET["K18"], "K001")

    def test_every_chassis_has_one_target(self):
        self.assertEqual(len(T.CHASSIS_TARGET), sum(len(v) for v in T.TARGET_CHASSIS.values()))


if __name__ == "__main__":
    unittest.main()
