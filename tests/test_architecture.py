"""Portable checks on the committed figure. Regeneration has optional font tools."""

import re
import struct
import unittest
from xml.etree import ElementTree as ET

from scripts.architecture import NAME, OUTPUT, corner_path, png_density


def artifact(ext):
    return (OUTPUT / (NAME + "." + ext)).read_bytes()


class FigureChecks(unittest.TestCase):
    def test_role_and_route_contract(self):
        svg = artifact("svg")
        root = ET.fromstring(svg)
        self.assertEqual(root.get("viewBox"), "0 0 1008 624")
        self.assertEqual(root.get("role"), "img")
        self.assertEqual(root.get("aria-labelledby").split(), [root[0].get("id"), root[1].get("id")])
        nodes = {e.get("id") for e in root.iter() if e.get("data-kind") == "role"}
        self.assertEqual(nodes, {"planner", "analyst", "visualization", "reviewer"})
        edges = {e.get("data-route"): e for e in root.iter() if e.get("data-route")}
        for name in ("clarify", "repair-sql", "repair-js", "reuse"):
            self.assertTrue(edges[name].get("stroke-dasharray"))
        for name in ("profile", "execute", "review", "pass", "follow-up", "replay-2"):
            self.assertEqual(edges[name].get("fill"), "none")
        text = root.findall(".//{http://www.w3.org/2000/svg}text")
        self.assertGreaterEqual(min(float(t.get("font-size")) for t in text)/2, 7)
        for term in ("0 model calls", "picked_annual", "Up to 2 repairs", "9 calls", "3 viewports"):
            self.assertIn(term, " ".join(e.text for e in text))
        self.assertIn(svg.rstrip(), artifact("html"))
        self.assertNotIn(b"<script", artifact("html"))
        self.assertIn(b"SIL OPEN FONT LICENSE", svg)
        self.assertTrue((OUTPUT / (NAME + ".md")).is_file())
        with self.assertRaises(ValueError):
            corner_path([(2, 1), (50, 40)])

    def test_pdf_vector_text_and_size(self):
        pdf = artifact("pdf")
        self.assertTrue(pdf.startswith(b"%PDF-"))
        self.assertEqual(len(re.findall(rb"/Type\s*/Page\b", pdf)), 1)
        self.assertRegex(pdf, rb"/MediaBox\s*\[\s*0\s+0\s+504\s+312\s*\]")
        self.assertNotRegex(pdf, rb"/Subtype\s*/(?:Image|Type3)\b")
        self.assertIn(b"/FontFile2", pdf)
        self.assertIn(b"/ToUnicode", pdf)

    def test_png_density_dimensions_and_checksum(self):
        png = artifact("png")
        self.assertEqual(struct.unpack(">II", png[16:24]), (2100, 1300))
        self.assertEqual(png.count(b"pHYs"), 1)
        i = png.index(b"pHYs") + 4
        self.assertEqual(struct.unpack(">IIB", png[i:i+9]), (11811, 11811, 1))
        self.assertEqual(png_density(png), png)
        with self.assertRaises(ValueError):
            png_density(png[:-1])
