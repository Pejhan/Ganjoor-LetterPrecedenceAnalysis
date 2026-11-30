"""Checks for poet isolation, word counts, and sparse graph rendering."""

import json
import re
import subprocess
import sys
import tempfile
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path
from unittest.mock import patch

import analyze
from analyze import FEATURED_POETS, POET_NAMES
from build import featured_catalog


class PoetAnalysisTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory(prefix="ganjoor-tests-")
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        self.data = self.root / "data"
        self.data.mkdir()
        (self.data / "manifest.json").write_text(json.dumps({"GeneratedAtUtc": "2026-11-20T00:00:00Z"}))
        for slug, text in (("alpha", "بَابا بابا تاب"), ("beta", "بدر بدر باد"), ("empty", "پ")):
            folder = self.data / "poets" / slug
            folder.mkdir(parents=True)
            (folder / "poet.json").write_text(json.dumps({"Nickname": slug}))
            (folder / "poem.json").write_text(json.dumps({"Verses": [{"Text": text}]}, ensure_ascii=False))

    def test_poets_choose_their_own_pairs_and_top_words(self):
        alpha = analyze.analyze_scope(self.data, "alpha")
        beta = analyze.analyze_scope(self.data, "beta")
        combined = analyze.analyze_scope(self.data)
        self.assertEqual(alpha["edges"]["ب"], "ا")
        self.assertEqual(beta["edges"]["ب"], "د")
        self.assertEqual(combined["edges"]["ب"], "ا")
        self.assertEqual(alpha["top_words"]["ب"], [("بابا", 4)])
        self.assertEqual(beta["top_words"]["ب"], [("بدر", 2)])
        self.assertEqual(alpha["top_words"]["ا"], [("بابا", 2), ("تاب", 1)])
        for i in range(32):
            self.assertEqual(combined["counts"][i], [a + b for a, b in zip(alpha["counts"][i], beta["counts"][i])])

    def test_viewer_catalog_has_all_and_ten_poets_with_latin_names(self):
        catalog = {"snapshot_date": "2026-11-20", "scopes": [
            {"poet_slug": slug} for slug in (None, "other", *reversed(FEATURED_POETS))
        ]}
        visible = featured_catalog(catalog)
        self.assertEqual([scope["poet_slug"] for scope in visible["scopes"]], [None, *FEATURED_POETS])
        self.assertEqual([scope["scope_name"] for scope in visible["scopes"]], ["All", *(POET_NAMES[slug] for slug in FEATURED_POETS)])
        self.assertTrue(all(scope["scope_name"].isascii() for scope in visible["scopes"]))
        self.assertEqual(len(visible["scopes"]), 11)
        self.assertEqual(visible["snapshot_date"], catalog["snapshot_date"])
        self.assertEqual(len(catalog["scopes"]), 12)
        self.assertTrue(all("scope_name" not in scope for scope in catalog["scopes"]))

    def test_terminal_letters_and_empty_scope_render(self):
        ns = {"s": "http://www.w3.org/2000/svg"}
        for slug in ("alpha", "beta", "empty"):
            analysis = analyze.analyze_scope(self.data, slug)
            for compact in (False, True):
                root = ET.fromstring(analyze.render_analysis(analysis, compact=compact))
                self.assertEqual(len(root.findall('.//s:g[@class="edge"]', ns)), len(analysis["edges"]))
                letters = {e.text for e in root.findall('.//s:text[@class="node"]', ns)}
                if slug == "beta":
                    self.assertIn("ر", letters)  # No outgoing pair, but still a target.

    def test_cli_stores_only_featured_poets_but_all_includes_the_whole_corpus(self):
        (self.data / "poets" / "alpha").rename(self.data / "poets" / "hafez")
        (self.data / "poets" / "beta").rename(self.data / "poets" / "saadi")
        extra = self.data / "poets" / "unused"
        extra.mkdir()
        (extra / "poem.json").write_text(json.dumps({"Verses": [{"Text": "ددد"}]}))
        for flag in ("--featured-poets", "--all-poets"):
            with self.subTest(flag=flag):
                output = self.root / flag.lstrip("-")
                subprocess.run([
                    sys.executable, str(Path(analyze.__file__)), "--data-dir", str(self.data),
                    flag, "--output-dir", str(output),
                ], check=True, capture_output=True)
                self.assertEqual({p.name for p in (output / "poets").iterdir()}, {"hafez", "saadi"})
                for folder in (output, output / "poets" / "hafez", output / "poets" / "saadi"):
                    stored = json.loads((folder / "analysis.json").read_text())
                    self.assertEqual({p.name for p in folder.iterdir() if p.is_file()}, {"analysis.json"})
                    self.assertIn("top_words", stored)
                    self.assertEqual(sum(stored["totals"]), stored["summary"]["letter_pair_count"])
                    ET.fromstring(analyze.render_analysis(stored))
                combined = json.loads((output / "analysis.json").read_text())
                dal = analyze.ALPHABET_INDEX["د"]
                self.assertEqual(combined["counts"][dal][dal], 2)
                self.assertEqual(combined["summary"]["verses_read"], 4)

    def test_single_poet_cli_preserves_all_and_other_poet_results(self):
        (self.data / "poets" / "alpha").rename(self.data / "poets" / "hafez")
        output = self.root / "results"
        analyze.save_analysis(output, analyze.analyze_scope(self.data))
        analyze.save_analysis(output / "poets" / "saadi", analyze.analyze_scope(self.data, "beta"))
        original = {path: path.read_bytes() for path in output.rglob("analysis.json")}
        revision = "a" * 40
        result = subprocess.run([
            sys.executable, str(Path(analyze.__file__)), "--data-dir", str(self.data),
            "--poet", "hafez", "--output-dir", str(output), "--source-revision", revision,
        ], check=True, capture_output=True, text=True)
        path = output / "poets" / "hafez" / "analysis.json"
        analysis = json.loads(path.read_text())
        self.assertEqual(analysis["summary"]["poet_slug"], "hafez")
        self.assertEqual(analysis["summary"]["source_revision"], revision)
        self.assertIn(str(path.parent), result.stdout)
        for existing, contents in original.items():
            self.assertEqual(existing.read_bytes(), contents)

    def test_invalid_poems_fail_with_the_input_path(self):
        path = self.data / "poets" / "alpha" / "poem.json"
        invalid = [b'{', b'\xff', b'[]', b'{}', b'{"Verses": null}',
                   b'{"Verses": [null]}', b'{"Verses": [{"Text": 42}]}']
        for contents in invalid:
            with self.subTest(contents=contents):
                path.write_bytes(contents)
                with self.assertRaises(ValueError) as error:
                    analyze.analyze_scope(self.data, "alpha")
                self.assertIn(str(path), str(error.exception))

    def test_unreadable_poem_fails_with_the_input_path(self):
        path = self.data / "poets" / "alpha" / "poem.json"
        with patch.object(Path, "open", side_effect=PermissionError("Permission denied")):
            with self.assertRaises(ValueError) as error:
                list(analyze.verse_texts(path))
        self.assertIn(str(path), str(error.exception))

    def test_corrupt_input_cli_fails_without_replacing_saved_results(self):
        path = self.data / "poets" / "alpha" / "poem.json"
        path.write_text('{')
        output = self.root / "results"
        output.mkdir()
        saved = output / "analysis.json"
        saved.write_text('previous results')
        result = subprocess.run([
            sys.executable, str(Path(analyze.__file__)), "--data-dir", str(self.data),
            "--output-dir", str(output),
        ], capture_output=True, text=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn(str(path), result.stderr)
        self.assertNotIn("Traceback", result.stderr)
        self.assertEqual(saved.read_text(), 'previous results')

    def test_metadata_is_not_counted_and_corrupt_manifest_is_reported(self):
        category = self.data / "poets" / "alpha" / "_cat.json"
        category.write_text(json.dumps({"Title": "بابا"}))
        analysis = analyze.analyze_scope(self.data, "alpha")
        self.assertEqual(analysis["summary"]["verses_read"], 1)
        manifest = self.data / "manifest.json"
        manifest.write_text('{')
        with self.assertRaises(ValueError) as error:
            analyze.analyze_scope(self.data, "alpha")
        self.assertIn(str(manifest), str(error.exception))

    def test_self_loop_and_multiple_cycles_render(self):
        counts = [[0] * 32 for _ in range(32)]
        edges = {"د": "د", "ا": "ب", "ب": "ا"}
        for source, target in edges.items():
            counts[analyze.ALPHABET_INDEX[source]][analyze.ALPHABET_INDEX[target]] = 1
        for compact in (False, True):
            svg = analyze.make_svg(None, counts, list(map(sum, counts)), edges, {}, None, 1, compact=compact)
            ET.fromstring(svg)

    def test_absolute_weight_can_reverse_relative_weight_for_the_same_relations(self):
        counts = [[0] * 32 for _ in range(32)]
        edges = {"ا": "ن", "ب": "ا"}
        for source, target, count in (("ا", "ن", 100), ("ا", "د", 99), ("ب", "ا", 20)):
            counts[analyze.ALPHABET_INDEX[source]][analyze.ALPHABET_INDEX[target]] = count
        ns = {"s": "http://www.w3.org/2000/svg"}
        widths = {}
        for metric in ("relative", "absolute"):
            root = ET.fromstring(analyze.make_svg(None, counts, list(map(sum, counts)), edges, {}, None, 1, compact=True, metric=metric))
            widths[metric] = {edge.get("data-source"): int(edge.find('s:path[@class="edge-line"]', ns).get("stroke-width")) for edge in root.findall('.//s:g[@class="edge"]', ns)}
        self.assertGreater(widths["relative"]["ب"], widths["relative"]["ا"])
        self.assertGreater(widths["absolute"]["ا"], widths["absolute"]["ب"])

    def test_deep_branches_stay_in_bounds_and_arrows_point_toward_target(self):
        # A deep tree below ا leaves much less room than the corpus-wide tree.
        edges = {"ا": "ن", "ن": "د", "د": "ر", "ر": "ا", "م": "ا", "ش": "م", "و": "ش", "ل": "و", "ج": "ل"}
        counts = [[0] * 32 for _ in range(32)]
        for source, target in edges.items():
            counts[analyze.ALPHABET_INDEX[source]][analyze.ALPHABET_INDEX[target]] = 1
        ns = {"s": "http://www.w3.org/2000/svg"}
        for compact in (False, True):
            root = ET.fromstring(analyze.make_svg(None, counts, list(map(sum, counts)), edges, {}, None, 1, compact=compact))
            positions = {node.text: (float(node.get("x")), float(node.get("y"))) for node in root.findall(".//s:text", ns) if node.get("class") in {"node", "cycle-node"}}
            for x, y in positions.values():
                self.assertTrue(60 < x < 1740 and 160 < y < 1535)
            for group in root.findall('.//s:g[@class="edge"]', ns):
                path = group.find("s:path", ns).get("d")
                if " L " not in path:
                    continue
                x1, y1, x2, y2 = map(float, re.findall(r"-?\d+(?:\.\d+)?", path))
                a, b = positions[group.get("data-source")], positions[group.get("data-target")]
                self.assertGreater((x2 - x1) * (b[0] - a[0]) + (y2 - y1) * (b[1] - a[1]), 0)


if __name__ == "__main__":
    unittest.main()
