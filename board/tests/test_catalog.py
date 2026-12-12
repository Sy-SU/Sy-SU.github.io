import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

BOARD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BOARD / "scripts"))
from build import build_site, prepare_history
from archive_lib import digest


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
                contest = value["contest"]
                self.assertEqual(contest["medal"], {"all": {"gold": 5, "silver": 10, "bronze": 15}})
                original = json.loads((BOARD / "history" / (slug + ".json")).read_bytes())
                self.assertEqual(runs, original["submissions"])
                starred = [t["id"] for t in teams if "unofficial" in t["group"]]
                old = "observers" if slug == "2025hzaupc" else "guest"
                self.assertEqual(starred, [t["id"] for t in original["teams"] if old in t["group"]])
                self.assertEqual(len(starred), 1)
                if slug == "2025hzaupc":
                    self.assertEqual(contest["group"], {"unofficial": "打星选手", "participants": "正式选手"})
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

    def test_public_index_and_contest_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "board"
            paths = []
            def fake_render(dest, package, base, title):
                paths.append(base)
                dest.mkdir(parents=True)
                (dest / "index.html").write_text(title)
            with patch("build.download", return_value=b"offline"), patch("build.render_app", side_effect=fake_render):
                build_site(BOARD, output)
            self.assertEqual(set(paths), {"/board/", "/board/2026whfpc/", "/board/2025hzaupc/", "/board/2026hzaupc/"})
            self.assertNotIn("location.replace", (output / "index.html").read_text())
            index = json.loads((output / "data/index/contest_list.json").read_bytes())
            self.assertEqual({e["board_link"] for e in index},
                             {"/2026/2026whfpc", "/2026/2026hzaupc", "/2025/2025hzaupc"})
            for entry in index:
                _, year, slug = entry["board_link"].split("/")
                self.assertEqual((output / year / "index.html").read_bytes(), (output / "index.html").read_bytes())
                config = entry["config"]
                self.assertEqual(set(config), {"contest_name", "start_time", "end_time", "freeze_time", "logo", "penalty"})
                self.assertTrue((Path(tmp) / config["logo"]["url"].lstrip("/")).is_file())
                data = output / slug / "data"
                manifest = json.loads((data / "manifest.json").read_bytes())
                item = manifest["final"] or manifest["frozen"]
                snapshot = (data / item["file"]).read_bytes()
                self.assertEqual(digest(snapshot), item["sha256"])
                contest = json.loads(snapshot)["contest"]
                self.assertEqual(config["freeze_time"], contest["freeze_time"])
                self.assertEqual("medal" in contest, slug.endswith("hzaupc"))
                for org in contest["organizations"]:
                    self.assertTrue((Path(tmp) / org["logo"]["url"].lstrip("/")).is_file())
            oval = (output / "logos/2025hzaupc/HUST.svg").read_bytes()
            self.assertIn(b"<ellipse", oval)
            self.assertEqual(oval, (output / "logos/2026hzaupc/HUST.svg").read_bytes())

    def test_path_traversal_fails_before_network_or_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "contests.json").write_text('{"default":"../escape","history":{}}')
            with patch("build.download") as get, self.assertRaises(ValueError):
                build_site(root, root / "out")
            get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
