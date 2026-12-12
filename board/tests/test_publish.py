import base64
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive_lib import digest, dumps
from record_archive import Recorder
from update import publish_final, refresh
from test_archives import fixture, END


class PublishTests(unittest.TestCase):
    def make_board(self, folder):
        board = Path(folder) / "board"
        board.mkdir()
        (board / "config.json").write_text(json.dumps({"contest_id": "dj-1", "base_path": "/board/",
                                                      "archive_source": "https://example.org/archive/",
                                                      "asset_source": "https://example.org"}))
        return board

    def test_update_only_copies_ciphertext_then_explicit_publish_retains_frozen(self):
        with tempfile.TemporaryDirectory() as folder:
            board = self.make_board(folder)
            key = os.urandom(32)
            source = Path(folder) / "source"
            recorder = Recorder(source, key)
            recorder.capture(fixture(), now=END - 1)
            full = fixture()
            full["contest"]["freeze_time"] = END
            recorder.capture(full, now=END + 1)
            def download(url, *args):
                return (source / "public" / url.rsplit("/", 1)[1]).read_bytes()
            with patch("update.download", side_effect=download):
                refresh(board)
            frozen = (board / "data/frozen.json").read_bytes()
            self.assertFalse((board / "data/final.json").exists())
            self.assertIsNone(json.loads((board / "data/manifest.json").read_text())["final"])
            self.assertTrue((board / "archives/final.enc.json").exists())
            result = publish_final(board, base64.b64encode(key).decode())
            self.assertIsNotNone(result["final"])
            self.assertEqual((board / "data/frozen.json").read_bytes(), frozen)
            self.assertEqual(json.loads((board / "data/final.json").read_text())["submissions"][1]["status"], "ACCEPTED")

    def test_wrong_key_leaves_public_final_absent(self):
        with tempfile.TemporaryDirectory() as folder:
            board = self.make_board(folder)
            source = Path(folder) / "source"
            key = os.urandom(32)
            recorder = Recorder(source, key)
            full = fixture()
            full["contest"]["freeze_time"] = END
            recorder.capture(full, now=END + 1)
            with patch("update.download", side_effect=lambda url,*a:(source/"public"/url.rsplit("/",1)[1]).read_bytes()):
                refresh(board)
            with self.assertRaises(ValueError):
                publish_final(board, base64.b64encode(os.urandom(32)).decode())
            self.assertFalse((board / "data/final.json").exists())

    def test_verified_archive_can_publish_without_the_original_server(self):
        with tempfile.TemporaryDirectory() as folder:
            board = self.make_board(folder)
            source = Path(folder) / "source"
            key = os.urandom(32)
            full = fixture();full["contest"]["freeze_time"] = END
            Recorder(source, key).capture(full, now=END + 1)
            with patch("update.download", side_effect=lambda url,*a:(source/"public"/url.rsplit("/",1)[1]).read_bytes()):
                refresh(board)
            config = json.loads((board / "config.json").read_text())
            config["state_source"] = "https://retired.example.org/state"
            (board / "config.json").write_text(json.dumps(config))
            with patch("update.download", side_effect=OSError("offline")) as request:
                publish_final(board, base64.b64encode(key).decode())
                request.assert_not_called()

    def test_update_after_publication_does_not_replace_public_final(self):
        with tempfile.TemporaryDirectory() as folder:
            board = self.make_board(folder)
            key = os.urandom(32)
            source = Path(folder) / "source"
            recorder = Recorder(source, key)
            recorder.capture(fixture(), now=END - 1)
            full = fixture();full["contest"]["freeze_time"] = END
            recorder.capture(full, now=END + 1)
            fetch = lambda url,*a:(source/"public"/url.rsplit("/",1)[1]).read_bytes()
            with patch("update.download", side_effect=fetch):
                refresh(board)
            publish_final(board, base64.b64encode(key).decode())
            before = (board / "data/final.json").read_bytes()
            full["submissions"][1]["status"] = "WRONG_ANSWER"
            recorder.capture(full, now=END + 2)
            with patch("update.download", side_effect=fetch):
                refresh(board)
            self.assertEqual((board / "data/final.json").read_bytes(), before)

    def test_color_repair_keeps_both_published_versions_scores_unchanged(self):
        with tempfile.TemporaryDirectory() as folder:
            board = self.make_board(folder)
            key = os.urandom(32);source = Path(folder) / "source"
            recorder = Recorder(source, key)
            recorder.capture(fixture(), now=END - 1)
            full = fixture();full["contest"]["freeze_time"] = END
            recorder.capture(full, now=END + 1)
            fetch = lambda url,*a:(source/"public"/url.rsplit("/",1)[1]).read_bytes()
            with patch("update.download", side_effect=fetch):
                refresh(board)
            publish_final(board, base64.b64encode(key).decode())
            previous_final = json.loads((board/"data/final.json").read_text())
            previous_frozen = json.loads((board/"data/frozen.json").read_text())
            full["contest"]["problems"][0]["balloon_color"] = {"background_color":"#FF6600","color":"#ffffff"}
            full["submissions"][1]["status"] = "WRONG_ANSWER"
            recorder.capture(full, now=END + 2)
            with patch("update.download", side_effect=fetch):
                refresh(board)
            for variant, previous in (("final",previous_final),("frozen",previous_frozen)):
                current=json.loads((board/"data"/(variant+".json")).read_text())
                self.assertEqual(current["submissions"],previous["submissions"])
                self.assertEqual(current["contest"]["problems"][0]["balloon_color"],full["contest"]["problems"][0]["balloon_color"])


if __name__ == "__main__":
    unittest.main()
