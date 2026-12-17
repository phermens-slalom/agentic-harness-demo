from __future__ import annotations

import unittest

from harness.control_plane.scorers import (
    is_sampled,
)


class Sampling(unittest.TestCase):
    def test_deterministic(self):
        for i in range(50):
            self.assertEqual(is_sampled(f"t{i}", "s", 40), is_sampled(f"t{i}", "s", 40))

    def test_edges(self):
        ids = [f"task-{i}" for i in range(200)]
        self.assertFalse(any(is_sampled(t, "s", 0) for t in ids))
        self.assertTrue(all(is_sampled(t, "s", 100) for t in ids))

    def test_rate_is_roughly_the_share(self):
        n = sum(is_sampled(f"task-{i}", "s", 30) for i in range(2000))
        self.assertTrue(500 < n < 700, n)

    def test_depends_on_the_scorer_name_and_is_monotonic(self):
        ids = [f"task-{i}" for i in range(300)]
        self.assertNotEqual([is_sampled(t, "a", 50) for t in ids], [is_sampled(t, "b", 50) for t in ids])
        for t in ids:
            if is_sampled(t, "a", 20):
                self.assertTrue(is_sampled(t, "a", 21))

    def test_pinned_values(self):
        # A change to the hash would silently change which runs get scored; these must be changed on purpose.
        pinned = [False, True, True, True, False, True, True, False]
        self.assertEqual([is_sampled(f"t{i}", "plan-quality", 50) for i in range(8)], pinned)
