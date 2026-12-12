import base64
import copy
import json
import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive_lib import atomic_write, digest, freeze_snapshot, project
from test_archives import CUTOFF, END, fixture
from update import PublicationPending, publish_final, refresh


class DirectArchiveTests(unittest.TestCase):
    def test_existing_frozen_archive_survives_migration_and_later_rejudges(self):
        key = base64.b64encode(os.urandom(32)).decode()
        with tempfile.TemporaryDirectory() as folder, patch.dict(os.environ, BOARD_ARCHIVE_KEY=key):
            board = Path(folder)
            atomic_write(board / "config.json", {"contest_id": "dj-1", "domjudge_api": "https://oj.example/api/v4",
                                                 "base_path": "/board/"})
            source = fixture()
            frozen = freeze_snapshot(source, CUTOFF)
            atomic_write(board / "data/frozen.json", frozen)
            item = {"file": "frozen.json", "sha256": digest(frozen), "source_sha256": digest(frozen),
                    "captured_at": "original capture", "locked": False, "reconstructed": False}
            atomic_write(board / "data/manifest.json", {"contest_id": "dj-1", "frozen": item, "final": None})
            with patch("domjudge_archive.collect", return_value=(project(source), False, CUTOFF)):
                self.assertEqual(refresh(board)["frozen"], item)
                with self.assertRaises(PublicationPending):
                    publish_final(board, key)
            final = copy.deepcopy(source)
            final["contest"]["freeze_time"] = END
            final["submissions"][0]["status"] = "WRONG_ANSWER"
            with patch("domjudge_archive.collect", return_value=(project(final), True, CUTOFF)):
                self.assertTrue(refresh(board)["frozen"]["locked"])
                archive = board / "archives/final.enc.json"
                ciphertext = archive.read_bytes()
                self.assertNotIn(b"WRONG_ANSWER", ciphertext)
                self.assertFalse((board / "data/final.json").exists())
                refresh(board)
                self.assertEqual(archive.read_bytes(), ciphertext)
            self.assertEqual(digest((board / "data/frozen.json").read_bytes()), item["sha256"])
            publish_final(board, key)
            self.assertEqual(json.loads((board / "data/final.json").read_text()), project(final))
