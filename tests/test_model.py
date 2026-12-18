"""Model checks on a synthetic delay table; no Spectre data needed."""
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "model"))
import edp  # noqa: E402
import replay  # noqa: E402
import streams  # noqa: E402


def grid(latest):
    """Every output settles at latest[v] ns; nothing is fast, so no padding is needed."""
    v = np.array([0.8, 0.9, 1.0])
    shape = (len(v), replay.NJ, 2, replay.NOUT)
    t_last = np.broadcast_to(np.array(latest)[:, None, None, None], shape).copy()
    names = ("t_setup", "t_setup_shadow", "t_hold_shadow", "t_detect", "e_reg", "e_razor_switch",
             "e_razor_hold", "e_recovery_logic", "buf_delay", "buf_energy", "e_rec")
    s = {n: np.full(len(v), 0.1) for n in names}
    s["t_setup_shadow"] = np.zeros(len(v))
    return SimpleNamespace(v=v, s=s, t_last=t_last, t_first=np.full(shape, 50.0))


class ShadowDelayCapTests(unittest.TestCase):
    def run_sweep(self, td_max):
        g = grid([8.0, 6.0, 4.0])      # shadow delay needed: 3, 1, 0 ns at 0.8, 0.9, 1.0 V
        code, toggle = replay.events(*streams.uniform(n=200))
        vlate = np.full(replay.NJ * 2 * replay.NOUT, -np.inf)
        old, edp.TD_MAX = edp.TD_MAX, td_max
        try:
            return edp.sweep(g, code, toggle, np.zeros(3), 2, np.full(replay.NOUT, -np.inf), vlate)
        finally:
            edp.TD_MAX = old

    def test_cap_rejects_voltages_needing_longer_shadow_delay(self):
        self.assertEqual(self.run_sweep(2.5)["ok"].tolist(), [False, True, True])

    def test_no_cap_accepts_all(self):
        self.assertEqual(self.run_sweep(np.inf)["ok"].tolist(), [True, True, True])

    def test_default_is_half_period(self):
        self.assertEqual(replay.TD_MAX, replay.T / 2)


if __name__ == "__main__":
    unittest.main()
