import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from build import build
from update import PublicationPending, require_release_window


class ReleaseWindowTests(unittest.TestCase):
    def test_before_deadline_never_requests_source_data(self):
        with patch("update.download") as request:
            with self.assertRaises(PublicationPending):
                require_release_window({"publish_not_before": "2100-01-01T18:30:00+08:00", "state_source": "https://example.org/state"})
            request.assert_not_called()

    def test_actual_end_and_fresh_source_are_required(self):
        config = {"publish_not_before": "2000-01-01T18:30:00+08:00", "state_source": "https://example.org/state"}
        for status in ({"phase": "running", "source_ok": True}, {"phase": "after", "source_ok": False}):
            with patch("update.download", return_value=json.dumps(status).encode()):
                with self.assertRaises(PublicationPending):
                    require_release_window(config)
        with patch("update.download", return_value=b'{"phase":"after","source_ok":true}'):
            require_release_window(config)

    def test_preparation_build_removes_any_old_contest_artifacts(self):
        with tempfile.TemporaryDirectory() as folder:
            board, output = Path(folder) / "board", Path(folder) / "output"
            board.mkdir();output.mkdir()
            (board / "config.json").write_text(json.dumps({"base_path": "/board/", "publish_not_before": "2100-01-01T18:30:00+08:00",
                                                          "workflow_url": "https://github.com/example/actions"}))
            (output / "final.json").write_text("SECRET_FINAL_RESULT")
            build(board, output)
            self.assertEqual([p.name for p in output.iterdir()], ["index.html"])
            self.assertNotIn("SECRET_FINAL_RESULT", (output / "index.html").read_text())


if __name__ == "__main__":
    unittest.main()
