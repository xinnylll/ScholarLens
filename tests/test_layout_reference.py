"""Small analytical checks for the independent SVG audit."""

import unittest
from math import sqrt

from tests.layout_reference import Section, compare, crossings, ink, labels, stress


def line(i, a, b, ends, width=1):
    a, b = complex(*a), complex(*b)
    return Section(i, frozenset(ends), a, b-a, abs(b-a), width)


class LayoutReadbackTests(unittest.TestCase):
    def test_count_crossing_once_and_skip_incident_segments(self):
        a = line(0, (0, 1), (3, 1), "ab")
        b = line(1, (1, 0), (1, 2), "cd")
        c = line(1, (2, 0), (2, 2), "cd")
        self.assertEqual(crossings([a, b, c]), 1)
        self.assertEqual(crossings([a, line(2, (2, 0), (2, 2), "bd")]), 0)
        self.assertEqual(crossings([a, a._replace(edge=3, ends=frozenset("ef"))]), 0)

    def test_ink_union_clipping_and_stroke_radius(self):
        # A horizontal stroke through a row of pixels, clipped on both sides.
        a = line(0, (-2, 1.5), (6, 1.5), "ab", width=2.25)
        self.assertEqual(ink([a, a], 4, 4), (4, 12))
        self.assertAlmostEqual(a.distance(7+2.5j), sqrt(2))

    def test_stress_respects_unreachable_pairs_and_rescaling(self):
        positions = {0:(0j, 2), 1:(4j, 1), 2:(8j, 1), 3:(4+1j, 2)}
        self.assertEqual(stress(positions, [(0, 1), (1, 2)]), 0)
        self.assertGreater(stress(positions, [(0, 1), (1, 2), (0, 2)]), 0)

    def test_overlap_and_changed_diagnostics(self):
        data = dict(labels=[(0, 0, 10, 10), (8, 0, 18, 10), (-4, 12, 2, 15)],
                    width=20, height=15)
        self.assertEqual(labels(data), dict(labels=3, clipped=1, label_overlap=1))
        for field in ("edge_crossings", "stress", "ambiguity", "ink_ratio", "node_overlap",
                      "weighted_ink_ratio", "node_edge_occlusion", "label_edge_occlusion"):
            with self.subTest(field=field), self.assertRaises(ValueError):
                compare({field: 2}, {field: 1})
