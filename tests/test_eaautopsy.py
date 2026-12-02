import unittest

import numpy as np
import pandas as pd

import eaautopsy as ea


class LedgerTests(unittest.TestCase):
    def test_breakeven_win_rate(self):
        self.assertAlmostEqual(ea.breakeven_win_rate(1.0, -1.0), 0.5)
        self.assertAlmostEqual(ea.breakeven_win_rate(0.5, -1.0), 2 / 3)
        self.assertTrue(np.isnan(ea.breakeven_win_rate(0.0, -1.0)))

    def test_autopsy_headline_numbers(self):
        led = pd.DataFrame(dict(net_r=[1.0, 1.0, -1.0, -1.0, -1.0], gross_r=[1.6, 1.6, -0.9, -0.9, -0.9],
                                mfe_r=[1.0, 1.0, 0.0, 0.1, 0.6], side=[-1] * 5, exit_reason=["target"] * 2 + ["stop"] * 3))
        a = ea.autopsy(led)
        self.assertEqual(a["trades"], 5); self.assertAlmostEqual(a["net_r"], -1.0); self.assertAlmostEqual(a["win_rate"], 0.4)
        self.assertAlmostEqual(a["pf"], 2 / 3); self.assertAlmostEqual(a["breakeven_win_rate"], 0.5)
        self.assertAlmostEqual(a["friction_r_per_trade"], 0.3); self.assertAlmostEqual(a["losers_ever_in_profit"], 1 / 3)
        txt = " ".join(a["findings"])
        self.assertIn("Costs eat a real gross edge", txt); self.assertIn("Direction bias: 100% of trades are shorts", txt)
        self.assertIn("needs a 50% win rate", txt)

    def test_no_gross_edge_finding(self):
        led = pd.DataFrame(dict(net_r=[-1.0, 0.5], gross_r=[-0.9, 0.3]))
        self.assertIn("No edge before costs", ea.autopsy(led)["findings"][0])

    def test_gate_saturation(self):
        self.assertTrue(ea.gate_saturation([0, 5, 10], [-0.3, -0.2, -0.1])["verdict"].startswith("cost-limited"))
        s = ea.gate_saturation([0, 5, 10, 20], [-0.30, -0.15, -0.14, -0.145])
        self.assertTrue(s["verdict"].startswith("edge-limited")); self.assertEqual(s["flattens_at"], 10.0)


class LintTests(unittest.TestCase):
    SRC = "input double InpMaxSpread = 50.0; // max spread (points)\ninput double InpMom = 40.0; // guard (points)\ninput int InpBB = 20; // period\n"

    def test_spread_cap_below_normal_spread_blocks_all(self):
        rows = ea.lint_mql5(self.SRC, {"index": dict(point=0.01, atr=12.0, spread=1.0)})
        flags = {r["input"]: r["flag"] for r in rows}
        self.assertTrue(flags["InpMaxSpread"].startswith("BLOCKS ALL")); self.assertNotIn("InpBB", flags)

    def test_same_points_mean_different_things(self):
        rows = ea.lint_mql5(self.SRC, {"gold": dict(point=0.01, atr=1.2, spread=0.15), "fx": dict(point=0.00001, atr=0.0008, spread=0.00008)})
        mom = {r["instrument"]: r for r in rows if r["input"] == "InpMom"}
        self.assertAlmostEqual(mom["gold"]["price_units"], 0.4); self.assertAlmostEqual(mom["fx"]["price_units"], 0.0004)
        self.assertTrue(mom["gold"]["flag"].startswith("tiny")); self.assertEqual(mom["fx"]["flag"], "ok")


if __name__ == "__main__":
    unittest.main()
