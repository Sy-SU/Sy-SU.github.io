"""Record the last genuine frozen snapshot and encrypted post-thaw snapshots."""
import argparse
import json
import logging
import os
import time
from datetime import datetime
from pathlib import Path

from archive_lib import absolute, atomic_write, decode_key, digest, dumps, encrypt_archive, freeze_snapshot, project, restore_problem_colors

LOG = logging.getLogger("board-archive")


class Recorder:
    def __init__(self, output, key, contest_id="dj-1", freeze_seconds=3600):
        self.output, self.key, self.contest_id = Path(output), key, contest_id
        self.freeze_seconds = freeze_seconds
        self.public, self.private = self.output / "public", self.output / "private"
        self.public.mkdir(parents=True, exist_ok=True)
        self.public.chmod(0o755)
        self.private.mkdir(parents=True, exist_ok=True, mode=0o700)
        self.private.chmod(0o700)
        path = self.private / "state.json"
        self.state = json.loads(path.read_text()) if path.exists() else {"contest_id": contest_id}
        if self.state["contest_id"] != contest_id:
            raise ValueError("Archive directory belongs to a different contest")

    def capture(self, source, now=None):
        now = time.time() if now is None else now
        value = project(source)
        frozen_path = self.public / "frozen.json"
        if frozen_path.exists():
            preserved = json.loads(frozen_path.read_text())
            repaired = restore_problem_colors(project(preserved), value)
            if digest(repaired) != digest(preserved):
                atomic_write(frozen_path, repaired)
                self.state["frozen"]["sha256"] = digest(repaired)
                self.state["frozen"]["metadata_updated_at"] = absolute(now)
        contest = value["contest"]
        start, end, source_freeze = (contest[k] for k in ("start_time", "end_time", "freeze_time"))
        thawed = self.freeze_seconds > 0 and source_freeze >= end
        cutoff = source_freeze if not thawed else self.state.get("cutoff", end - self.freeze_seconds)
        if not start <= cutoff <= end:
            raise ValueError("Saved freeze time no longer matches the source contest")
        if not thawed:
            self.state["cutoff"] = cutoff
        if (not thawed and not self.state.get("locked")) or not frozen_path.exists():
            frozen = freeze_snapshot(value, cutoff)
            checksum = digest(frozen)
            if checksum != self.state.get("frozen", {}).get("sha256"):
                atomic_write(frozen_path, frozen)
                self.state["frozen"] = {"sha256": checksum, "captured_at": absolute(now),
                                        "reconstructed": thawed, "freeze_time": cutoff}
        if thawed:
            self.state["locked"] = True
        final_ready = now >= end and (thawed or self.freeze_seconds == 0)
        if final_ready and (digest(value) != self.state.get("final_plaintext_sha256")
                            or self.state["frozen"]["sha256"] != self.state.get("final_frozen_sha256")):
            header = {"contest_id": self.contest_id, "captured_at": absolute(now),
                      "frozen_sha256": self.state["frozen"]["sha256"], "contest_end_time": end}
            encrypted = encrypt_archive(value, self.key, header)
            atomic_write(self.private / "final.json", value, 0o600)
            atomic_write(self.public / "final.enc.json", encrypted)
            self.state["final_plaintext_sha256"] = digest(value)
            self.state["final_frozen_sha256"] = self.state["frozen"]["sha256"]
            self.state["final"] = {"sha256": digest(encrypted), "captured_at": header["captured_at"]}
        manifest = {"format": "xcpcio-archive-source-v1", "contest_id": self.contest_id,
                    "frozen": {**self.state["frozen"], "locked": bool(self.state.get("locked"))},
                    "final": self.state.get("final")}
        atomic_write(self.private / "state.json", self.state, 0o600)
        atomic_write(self.public / "manifest.json", manifest)
        return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--snapshot", type=Path, default=Path("/var/lib/xcpcio/public/current.json"))
    parser.add_argument("--status", type=Path, default=Path("/var/lib/xcpcio/public/status.json"))
    parser.add_argument("--output", type=Path, default=Path("/var/lib/xcpcio-pages-archive"))
    parser.add_argument("--once", action="store_true")
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
    recorder = Recorder(args.output, decode_key(os.environ["BOARD_ARCHIVE_KEY"]),
                        os.environ.get("ARCHIVE_CONTEST_ID", "dj-1"), int(os.environ.get("ARCHIVE_FREEZE_SECONDS", "3600")))
    while True:
        try:
            status = json.loads(args.status.read_text())
            stamp = datetime.fromisoformat(status["last_success"]).timestamp()
            if status.get("contest_id") != recorder.contest_id:
                raise ValueError("Source health belongs to another contest")
            if not status.get("ok") or time.time() - stamp > 120:
                raise ValueError("Source snapshot is stale; retaining previous archives")
            recorder.capture(json.loads(args.snapshot.read_text()))
        except Exception as error:
            LOG.warning("Archive update retained previous files: %s", type(error).__name__)
            if args.once:
                raise
        if args.once:
            break
        time.sleep(5)


if __name__ == "__main__":
    main()
