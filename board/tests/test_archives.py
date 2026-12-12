import base64
import copy
import json
import os
import stat
import sys
import tempfile
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from archive_lib import decrypt_archive, decode_key, digest, dumps, encrypt_archive, freeze_snapshot, project
from record_archive import Recorder

START = 10000
END = START + 18000
CUTOFF = START + 14400


def fixture():
    return {"contest": {"contest_name": "Test contest", "start_time": START, "end_time": END,
                         "freeze_time": CUTOFF, "penalty": 1200,
                         "problems": [{"id": "A", "label": "A", "color": "#ff0000"}],
                         "group": {}, "organizations": [], "options": {}},
            "teams": [{"id": "t1", "name": "Public team", "private_ip": "SECRET_IP"}],
            "submissions": [{"id": "s1", "team_id": "t1", "problem_id": "A", "timestamp": 60,
                             "status": "ACCEPTED", "private_code": "SECRET_SOURCE"},
                            {"id": "s2", "team_id": "t1", "problem_id": "A", "timestamp": 14400,
                             "status": "ACCEPTED", "judgement_type_id": "SECRET_VERDICT"}]}


class ArchiveTests(unittest.TestCase):
    def test_frozen_and_encrypted_final_keep_every_team_with_an_attempt(self):
        snapshot = fixture()
        snapshot["teams"].extend([{"id": "t2", "name": "After freeze"}, {"id": "idle", "name": "Idle"}])
        snapshot["submissions"][0]["status"] = "COMPILATION_ERROR"
        snapshot["submissions"][1]["team_id"] = "t2"
        frozen = freeze_snapshot(snapshot, CUTOFF)
        self.assertEqual(frozen["submissions"][1]["status"], "PENDING")
        key = os.urandom(32)
        snapshot["contest"]["freeze_time"] = END
        final, _ = decrypt_archive(encrypt_archive(snapshot, key, {"contest_id": "dj-1"}), key, "dj-1")
        self.assertEqual(final["submissions"][1]["status"], "ACCEPTED")
        for board in (frozen, final):
            self.assertEqual([team["id"] for team in board["teams"]], ["t1", "t2"])
        snapshot["submissions"] = []
        self.assertEqual(project(snapshot)["teams"], [])

    def test_native_balloon_colors_survive_projection_freeze_and_encryption(self):
        source = fixture()
        source["contest"]["problems"][0]["balloon_color"] = {"background_color": "#FF6600", "color": "#ffffff",
                                                            "private_verdict": "SECRET_BALLOON_FIELD"}
        expected = {"background_color": "#FF6600", "color": "#ffffff"}
        self.assertEqual(project(source)["contest"]["problems"][0]["balloon_color"], expected)
        self.assertEqual(freeze_snapshot(source, CUTOFF)["contest"]["problems"][0]["balloon_color"], expected)
        key = os.urandom(32)
        restored, _ = decrypt_archive(encrypt_archive(source, key, {"contest_id": "dj-1"}), key, "dj-1")
        self.assertEqual(restored["contest"]["problems"][0]["balloon_color"], expected)
        self.assertNotIn(b"SECRET_BALLOON_FIELD", dumps(restored))

    def test_missing_colors_can_be_repaired_after_thaw_without_replacing_frozen_scores(self):
        with tempfile.TemporaryDirectory() as folder:
            key = os.urandom(32)
            recorder = Recorder(folder, key)
            recorder.capture(fixture(), now=END - 1)
            path = Path(folder) / "public/frozen.json"
            old = json.loads(path.read_text())
            source = fixture();source["contest"]["freeze_time"] = END
            source["contest"]["problems"][0]["balloon_color"] = {"background_color": "#FF0000", "color": "#ffffff"}
            source["submissions"][0]["status"] = "WRONG_ANSWER"
            recorder.capture(source, now=END + 1)
            repaired = json.loads(path.read_text())
            self.assertEqual(repaired["submissions"], old["submissions"])
            self.assertEqual(repaired["contest"]["problems"][0]["balloon_color"], source["contest"]["problems"][0]["balloon_color"])
            final, meta = decrypt_archive(json.loads((Path(folder)/"public/final.enc.json").read_text()), key, "dj-1")
            self.assertEqual(meta["frozen_sha256"], digest(path.read_bytes()))
            self.assertEqual(final["contest"]["problems"][0]["balloon_color"], source["contest"]["problems"][0]["balloon_color"])

    def test_public_directory_remains_readable_under_service_umask(self):
        with tempfile.TemporaryDirectory() as folder:
            previous = os.umask(0o027)
            try:
                Recorder(folder, os.urandom(32)).capture(fixture(), now=END - 1)
            finally:
                os.umask(previous)
            self.assertEqual(stat.S_IMODE((Path(folder) / "public").stat().st_mode), 0o755)
            self.assertEqual(stat.S_IMODE((Path(folder) / "private").stat().st_mode), 0o700)

    def test_freeze_masks_boundary_and_drops_private_fields(self):
        frozen = freeze_snapshot(fixture(), CUTOFF)
        self.assertEqual([s["status"] for s in frozen["submissions"]], ["ACCEPTED", "PENDING"])
        self.assertNotIn(b"SECRET", dumps(frozen))

    def test_capture_retains_last_genuine_frozen_snapshot_after_thaw(self):
        with tempfile.TemporaryDirectory() as folder:
            recorder = Recorder(folder, os.urandom(32))
            recorder.capture(fixture(), now=END - 1)
            path = Path(folder) / "public/frozen.json"
            before = path.read_bytes()
            full = fixture()
            full["contest"]["freeze_time"] = END
            full["submissions"][0]["status"] = "WRONG_ANSWER"
            manifest = recorder.capture(full, now=END + 10)
            self.assertTrue(manifest["frozen"]["locked"])
            self.assertEqual(path.read_bytes(), before)
            self.assertNotIn(b'"status":"ACCEPTED"', (Path(folder) / "public/final.enc.json").read_bytes())

    def test_private_final_is_encrypted_and_uses_restrictive_permissions(self):
        with tempfile.TemporaryDirectory() as folder:
            key = os.urandom(32)
            recorder = Recorder(folder, key)
            recorder.capture(fixture(), now=END - 1)
            full = fixture()
            full["contest"]["freeze_time"] = END
            recorder.capture(full, now=END + 1)
            final, metadata = decrypt_archive(json.loads((Path(folder) / "public/final.enc.json").read_text()), key, "dj-1")
            self.assertEqual(final["submissions"][1]["status"], "ACCEPTED")
            self.assertEqual(metadata["frozen_sha256"], digest((Path(folder) / "public/frozen.json").read_bytes()))
            self.assertEqual(stat.S_IMODE((Path(folder) / "private/final.json").stat().st_mode), 0o600)
            self.assertEqual(stat.S_IMODE((Path(folder) / "private").stat().st_mode), 0o700)
            self.assertFalse((Path(folder) / "public/final.json").exists())

    def test_final_requires_thaw_and_end_not_only_clock(self):
        with tempfile.TemporaryDirectory() as folder:
            recorder = Recorder(folder, os.urandom(32))
            recorder.capture(fixture(), now=END + 100)
            self.assertFalse((Path(folder) / "public/final.enc.json").exists())
            full = fixture()
            full["contest"]["freeze_time"] = END
            recorder.capture(full, now=END - 1)
            self.assertFalse((Path(folder) / "public/final.enc.json").exists())
            recorder.capture(full, now=END + 1)
            self.assertTrue((Path(folder) / "public/final.enc.json").exists())

    def test_restart_keeps_the_original_freeze_snapshot(self):
        with tempfile.TemporaryDirectory() as folder:
            key = os.urandom(32)
            recorder = Recorder(folder, key)
            first = recorder.capture(fixture(), now=END - 1)["frozen"]["sha256"]
            full = fixture()
            full["contest"]["freeze_time"] = END
            second = Recorder(folder, key).capture(full, now=END + 1)
            self.assertEqual(first, second["frozen"]["sha256"])

    def test_initial_post_thaw_export_is_masked_and_marked_reconstructed(self):
        with tempfile.TemporaryDirectory() as folder:
            full = fixture()
            full["contest"]["freeze_time"] = END
            metadata = Recorder(folder, os.urandom(32)).capture(full, now=END + 1)
            self.assertTrue(metadata["frozen"]["reconstructed"])
            frozen = json.loads((Path(folder) / "public/frozen.json").read_text())
            self.assertEqual(frozen["submissions"][1]["status"], "PENDING")

    def test_wrong_key_and_tampering_never_decrypt(self):
        key = os.urandom(32)
        envelope = encrypt_archive(fixture(), key, {"contest_id": "dj-1"})
        with self.assertRaises(ValueError):
            decrypt_archive(envelope, os.urandom(32), "dj-1")
        altered = copy.deepcopy(envelope)
        altered["ciphertext"] = base64.b64encode(b"tampered").decode()
        with self.assertRaises(ValueError):
            decrypt_archive(altered, key, "dj-1")
        with self.assertRaises(ValueError):
            decrypt_archive(envelope, key, "another-contest")

    def test_key_must_be_256_bits(self):
        with self.assertRaises(ValueError):
            decode_key("wrong")
        key = os.urandom(32)
        self.assertEqual(decode_key(base64.b64encode(key).decode()), key)


if __name__ == "__main__":
    unittest.main()
