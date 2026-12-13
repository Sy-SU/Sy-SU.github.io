"""Collect one archive directly from the competition OJ in a GitHub runner."""
import json
import os
import time

from archive_lib import (absolute, atomic_write, decode_key, decrypt_archive, digest,
                         encrypt_archive, freeze_snapshot, project)
from domjudge import Api, COLLECTIONS, convert, epoch, seconds


def store_banner(board, api, contest):
    banners = contest.get("banner") or []
    if not banners:
        return None
    raw, mime = api.fetch(banners[0]["href"], binary=True, include_inactive=True)
    extension = {"image/png": "png", "image/jpeg": "jpg", "image/webp": "webp"}[mime]
    checksum = digest(raw)
    relative = f"assets/{checksum[:24]}.{extension}"
    source_url = f"/data/assets/banner-{checksum[:16]}.{extension}"
    atomic_write(board / "data" / relative, raw)
    mapping_path = board / "data/assets-map.json"
    mapping = json.loads(mapping_path.read_text()) if mapping_path.exists() else {}
    mapping[source_url] = relative
    atomic_write(mapping_path, mapping)
    return {"url": source_url}


def collect(board, config):
    api = Api(config["domjudge_api"], config["contest_id"])
    contest = api.get()
    if contest.get("id") != api.cid:
        raise ValueError("Unexpected contest ID")
    state = api.get("state")
    now = time.time()
    if not state.get("ended") or epoch(state["ended"]) > now:
        raise ValueError("DOMjudge has not confirmed the end of this contest")
    metadata = {name: api.get(name) for name in COLLECTIONS}
    metadata["contest"] = contest
    snapshot = convert(metadata, api.get("submissions"), api.get("judgements"), state,
                       now=now, unofficial_ids=set(config.get("unofficial_group_ids", [])))
    if api.get("state") != state:
        raise ValueError("Contest state changed during fetch. Run the workflow again.")
    banner = store_banner(board, api, contest)
    if banner:
        snapshot["contest"]["banner"] = banner
    thawed = bool(state.get("thawed") and epoch(state["thawed"]) <= now)
    duration = seconds(contest.get("scoreboard_freeze_duration") or 0)
    cutoff = epoch(state["frozen"]) if state.get("frozen") else snapshot["contest"]["end_time"] - duration
    return project(snapshot), thawed, cutoff


def refresh_direct(board, config, localize_images):
    snapshot, thawed, cutoff = collect(board, config)
    manifest_path = board / "data/manifest.json"
    previous = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    if previous and previous.get("contest_id") != config["contest_id"]:
        raise ValueError("Stored snapshot belongs to a different contest")
    frozen_path = board / "data/frozen.json"
    frozen = dict(previous.get("frozen") or {})
    if frozen and (frozen["file"] != "frozen.json" or digest(frozen_path.read_bytes()) != frozen["sha256"]):
        raise ValueError("Stored frozen snapshot checksum mismatch")
    if not thawed and frozen.get("locked"):
        raise ValueError("DOMjudge is frozen again. Preserved the archived results.")
    now = absolute(time.time())
    if not frozen or not thawed:
        source = freeze_snapshot(snapshot, cutoff)
        localized = localize_images(source, board, config)
        checksum = digest(localized)
        if checksum != frozen.get("sha256"):
            if previous.get("final"):
                raise ValueError("The frozen snapshot for an already published final changed")
            atomic_write(frozen_path, localized)
            frozen = {"file": "frozen.json", "sha256": checksum, "source_sha256": digest(source),
                      "captured_at": now, "reconstructed": thawed}
    frozen["locked"] = thawed
    if thawed:
        key = decode_key(os.environ.get("BOARD_ARCHIVE_KEY", ""))
        path = board / "archives/final.enc.json"
        existing, header = (None, {})
        if path.exists():
            existing, header = decrypt_archive(json.loads(path.read_text()), key, config["contest_id"])
        if existing != snapshot or header.get("frozen_sha256") != frozen["source_sha256"]:
            metadata = {"contest_id": config["contest_id"], "captured_at": now,
                        "frozen_sha256": frozen["source_sha256"], "contest_end_time": snapshot["contest"]["end_time"]}
            atomic_write(path, encrypt_archive(snapshot, key, metadata))
    manifest = {"format": "xcpcio-pages-v1", "contest_id": config["contest_id"], "release_validated": True,
                "frozen": frozen, "final": previous.get("final")}
    atomic_write(manifest_path, manifest)
    print(f"DOMjudge {config['contest_id']}: {len(snapshot['teams'])} teams, "
          f"{len(snapshot['contest']['problems'])} problems, {len(snapshot['submissions'])} submissions; "
          f"scoreboard {'thawed' if thawed else 'frozen'}.")
    return manifest
