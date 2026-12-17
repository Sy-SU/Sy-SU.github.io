import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

BOARD = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BOARD / "scripts"))
from build import build_resolver, build_site, prepare_history, validate_final_table
from archive_lib import digest, freeze_snapshot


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
                else:
                    self.assertEqual(contest["group"], {
                        "external": "校外选手", "internal": "校内选手", "unofficial": "打星选手",
                    })
                solved = {(s["team_id"], s["problem_id"]) for s in runs if s["status"] == "ACCEPTED"}
                self.assertEqual((len(teams), len(runs), len(solved)), totals)
                self.assertEqual({t["id"] for t in teams}, {s["team_id"] for s in runs})
                self.assertEqual(len({r["id"] for r in runs}), len(runs))
                self.assertEqual({p["label"] for p in value["contest"]["problems"]}, set("ABCDEFGHIJKLM"))
                for problem in value["contest"]["problems"]:
                    self.assertRegex(problem["balloon_color"]["background_color"], r"^#[0-9A-F]{6}$")
                logos = BOARD / "history" / slug / "logos"
                self.assertEqual({t["organization_id"] for t in teams}, {f.stem for f in logos.glob("*.jpeg")})

    def test_wuhan_replay_includes_extension_not_placeholders(self):
        data = json.loads((BOARD / "history/2024whfpc.json").read_bytes())
        runs, teams = data["submissions"], data["teams"]
        self.assertEqual((len(teams), len(runs)), (361, 6500))
        self.assertEqual(len({r["id"] for r in runs}), len(runs))
        self.assertEqual({t["id"] for t in teams}, {s["team_id"] for s in runs})
        self.assertEqual(sum(s["timestamp"] >= 18000 for s in runs), 184)
        self.assertTrue(all(0 <= s["timestamp"] < 18600 for s in runs))
        self.assertEqual(sum(s["status"] == "ACCEPTED" for s in runs), 1812)
        self.assertEqual(data["contest"]["end_time"] - data["contest"]["start_time"], 18600)

    def test_wuhan_final_only_matches_pdf(self):
        data = json.loads((BOARD / "history/2025whfpc.json").read_bytes())
        validate_final_table(data)
        self.assertEqual(data["submissions"], [])
        rows = [t["standing"] for t in data["teams"]]
        self.assertEqual(len(rows), 368)
        self.assertEqual(sum(not row["solved"] for row in rows), 19)
        cells = list(zip(*(r["cells"] for r in rows)))
        self.assertEqual([sum(c is not None and c["minute"] is not None for c in col) for col in cells],
                         [172, 143, 46, 1, 57, 84, 109, 26, 2, 5, 1, 349, 6])
        self.assertEqual([sum(c["attempts"] - int(c["minute"] is not None) for c in col if c) for col in cells],
                         [525, 486, 611, 36, 315, 817, 156, 92, 22, 21, 12, 313, 53])
        for col in cells:
            self.assertEqual([c["minute"] for c in col if c and c["first"]],
                             [min(c["minute"] for c in col if c and c["minute"] is not None)])
        rows[0]["penalty"] += 1
        with self.assertRaises(ValueError):
            validate_final_table(data)
        rows[0]["penalty"] -= 1
        data["teams"][0]["email"] = "unreviewed"
        with self.assertRaises(ValueError):
            validate_final_table(data)

    def test_history_requires_reviewed_checksum(self):
        with tempfile.TemporaryDirectory() as tmp, self.assertRaises(ValueError):
            prepare_history(BOARD, Path(tmp), "2026hzaupc", "wrong", "/board/2026hzaupc/")

    def test_public_index_and_contest_paths(self):
        with tempfile.TemporaryDirectory() as tmp:
            output = Path(tmp) / "board"
            paths = []
            official_only = []
            resolver_links = []
            def fake_render(dest, package, base, title, **kwargs):
                paths.append(base)
                if kwargs.get("official_first_solves_only"):
                    official_only.append(base)
                if kwargs.get("standalone_resolver"):
                    resolver_links.append(base)
                dest.mkdir(parents=True)
                (dest / "index.html").write_text(title)
            with patch("build.download", return_value=b"offline"), patch("build.render_app", side_effect=fake_render):
                build_site(BOARD, output)
            slugs = {"2026whfpc", "2025whfpc", "2024whfpc", "2025hzaupc", "2026hzaupc"}
            self.assertEqual(set(paths), {"/board/"} | {f"/board/{s}/" for s in slugs})
            self.assertEqual(official_only, ["/board/2026whfpc/"])
            self.assertEqual(resolver_links, ["/board/2026whfpc/"])
            self.assertEqual(list(output.glob("*/resolver/index.html")),
                             [output / "2026whfpc/resolver/index.html"])
            page = (output / "2026whfpc/resolver/index.html").read_text(encoding="utf-8")
            self.assertIn("ICPC Software License", page)
            self.assertNotIn("@@RESOLVER@@", page)
            replay = json.loads(page.split('id="data">', 1)[1].split('</script>', 1)[0])
            self.assertEqual((replay["cut"], len(replay["early"])), (108, 189))
            self.assertEqual((len(replay["manual"]), len(replay["cards"])), (526, 43))
            self.assertEqual(replay["manual"][-1][0], len(replay["changes"]))
            self.assertNotIn("location.replace", (output / "index.html").read_text())
            index = json.loads((output / "data/index/contest_list.json").read_bytes())
            self.assertEqual({e["board_link"] for e in index}, {f"/{s[:4]}/{s}" for s in slugs})
            self.assertEqual(len({e["config"]["logo"]["url"] for e in index if e["board_link"].endswith("whfpc")}), 1)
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

    def test_resolver_skips_contest_without_public_manifest(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "2026whfpc").mkdir()
            build_resolver(BOARD, root, "2026whfpc")
            self.assertFalse((root / "2026whfpc/resolver").exists())

    def test_whfpc_final_matches_preserved_frozen_board(self):
        data = BOARD / "data"
        manifest = json.loads((data / "manifest.json").read_bytes())
        final = json.loads((data / manifest["final"]["file"]).read_bytes())
        frozen = json.loads((data / manifest["frozen"]["file"]).read_bytes())
        self.assertEqual(digest(final), manifest["final"]["sha256"])
        self.assertEqual(final["contest"]["freeze_time"], final["contest"]["end_time"])
        self.assertEqual((len(final["teams"]), len(final["submissions"])), (297, 3156))
        self.assertFalse(any(run["status"] == "PENDING" for run in final["submissions"]))
        self.assertEqual(freeze_snapshot(final, frozen["contest"]["freeze_time"]), frozen)

    def test_path_traversal_fails_before_network_or_writes(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            (root / "contests.json").write_text('{"default":"../escape","history":{}}')
            with patch("build.download") as get, self.assertRaises(ValueError):
                build_site(root, root / "out")
            get.assert_not_called()


if __name__ == "__main__":
    unittest.main()
