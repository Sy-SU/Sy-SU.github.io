import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

BOARD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BOARD / "scripts"))
from build import build_site, prepare_history


class ContestCatalogTests(unittest.TestCase):
    def test_public_history_is_independent_of_domjudge(self):
        catalog = json.loads((BOARD / "contests.json").read_text())
        self.assertEqual(catalog["default"], "2026whfpc")
        for slug, totals in {"2025hzaupc": (88, 1572, 440), "2026hzaupc": (91, 1635, 365)}.items():
            with self.subTest(slug=slug), tempfile.TemporaryDirectory() as tmp:
                folder = Path(tmp)
                prepare_history(BOARD, folder, slug, catalog["history"][slug], "/board/" + slug + "/")
                value = json.loads((folder / "data/final.json").read_text())
                teams, runs = value["teams"], value["submissions"]
                solved = {(s["team_id"], s["problem_id"]) for s in runs if s["status"] == "ACCEPTED"}
                self.assertEqual((len(teams), len(runs), len(solved)), totals)
                self.assertEqual({t["id"] for t in teams}, {s["team_id"] for s in runs})
                self.assertEqual(len({r["id"] for r in runs}), len(runs))
                self.assertEqual({p["label"] for p in value["contest"]["problems"]}, set("ABCDEFGHIJKLM"))
                for problem in value["contest"]["problems"]:
                    self.assertRegex(problem["balloon_color"]["background_color"], r"^#[0-9A-F]{6}$")
                logos = BOARD / "history" / slug / "logos"
                self.assertEqual({t["organization_id"] for t in teams}, {f.stem for f in logos.glob("*.jpeg")})

    def test_history_requires_reviewed_checksum(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            prepare_history(BOARD, Path(tmp), "2026hzaupc", "wrong", "/board/2026hzaupc/")

    def test_contest_paths_and_legacy_redirect(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "board"
            paths = []
            def fake_render(board, dest, package, **kwargs):
                settings = json.loads((board / "config.json").read_text())
                paths.append(kwargs.get("public_base") or settings["base_path"])
                dest.mkdir(parents=True)
            with patch("build.download", return_value=b"offline"), patch("build.build", side_effect=fake_render):
                build_site(BOARD, output)
            self.assertEqual(set(paths), {"/board/2026whfpc/", "/board/2025hzaupc/", "/board/2026hzaupc/"})
            redirect = (output / "index.html").read_text()
            self.assertIn("./2026whfpc/", redirect)
            self.assertIn("location.search+location.hash", redirect)

    def test_path_traversal_fails_before_network_or_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "contests.json").write_text('{"default":"../escape","history":{}}')
            with patch("build.download") as get, self.assertRaises(ValueError):
                build_site(root, root / "out")
            get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
