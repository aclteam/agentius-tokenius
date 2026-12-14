import os
import random
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
import hillclimb as h  # noqa: E402

N = h.W * h.H


def flat(v):
    return [v] * N


class MetricsTest(unittest.TestCase):
    def test_static_dark_is_unreadable(self):
        m = h.compute_metrics([flat(5)] * 10)
        self.assertEqual(m["high_motion_share"], 0)
        self.assertEqual(m["readability_penalty"], 1.0)
        self.assertEqual(m["proxy_score"], 0)

    def test_strobe_flags_spikes_and_motion(self):
        m = h.compute_metrics([flat(0 if i % 2 else 255) for i in range(20)])
        self.assertEqual(m["high_motion_share"], 1.0)
        self.assertEqual(m["brightness_spike_share"], 1.0)
        self.assertGreater(m["readability_penalty"], 0.9)

    def test_moderate_noise_scores_positive(self):
        rnd = random.Random(1)
        frames = []
        for i in range(40):
            base = [60 + (k % 64) + (i % 7) * 3 for k in range(N)]  # textured, so not flat
            if 10 <= i < 20:  # an action burst
                base = [min(255, max(0, p + rnd.randint(-90, 90))) for p in base]
            frames.append(base)
        m = h.compute_metrics(frames)
        self.assertGreater(m["shot_variance"], 0)
        self.assertGreater(m["proxy_score"], 0)
        self.assertLess(m["readability_penalty"], 0.5)

    def test_too_few_frames(self):
        self.assertIn("error", h.compute_metrics([flat(1)]))

    def test_aggregate_and_compare(self):
        def doc(label, s):
            b = [{"seed": 7, "metrics": {"proxy_score": s, "high_motion_share": 0.3}}]
            return {"label": label, "battles": b, "aggregate": h.aggregate(b)}
        out = h.format_compare(doc("a", 40.0), doc("b", 55.0))
        self.assertIn("+15", out)
        self.assertIn("human A/B", out)

    def test_dry_run_needs_no_engine(self):
        rc = h.main(["run", "dry-test", "--dry-run", "--engine", "/nonexistent"])
        self.assertEqual(rc, 0)
        self.assertFalse(os.path.exists(os.path.join(h.RESULTS, "dry-test")))


if __name__ == "__main__":
    unittest.main()
