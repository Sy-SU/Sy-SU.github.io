"""Refresh public frozen data, or explicitly publish an authenticated final archive."""
import argparse
import copy
import json
import os
import re
import time
from pathlib import Path
from datetime import datetime
from urllib.error import HTTPError, URLError
from urllib.parse import urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

from archive_lib import absolute, atomic_write, decode_key, decrypt_archive, digest, dumps, project, restore_problem_colors, without_problem_colors

BOARD = Path(__file__).resolve().parents[1]


class PublicationPending(ValueError):
    pass


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


def download(url, limit=12 * 1024 * 1024):
    if urlsplit(url).scheme != "https" or urlsplit(url).username:
        raise ValueError("Archive sources must use HTTPS")
    opener = build_opener(ProxyHandler({}), NoRedirect())
    with opener.open(Request(url, headers={"Cache-Control": "no-cache", "User-Agent": "xcpcio-pages-archive/1"}), timeout=25) as response:
        data = response.read(limit + 1)
    if len(data) > limit:
        raise ValueError("Archive source is unexpectedly large")
    return data


def require_release_window(config, now=None):
    now = time.time() if now is None else now
    boundary = config.get("publish_not_before")
    if boundary and now < datetime.fromisoformat(boundary).timestamp():
        raise PublicationPending("正式数据将在 2026-12-12 18:30 后发布；当前仅保存和验证")
    if config.get("state_source"):
        status = json.loads(download(config["state_source"]))
        if status.get("phase") != "after" or not status.get("source_ok"):
            raise PublicationPending("比赛尚未确认结束，正式数据继续保存在服务器")


def localize_images(snapshot, board, config):
    value = project(snapshot)
    map_path = board / "data/assets-map.json"
    mapping = json.loads(map_path.read_text()) if map_path.exists() else {}
    for name in ("banner", "logo"):
        image = value["contest"].get(name)
        if not image:
            continue
        url = image["url"] if isinstance(image, dict) else image
        if not isinstance(url, str) or not re.fullmatch(r"/data/assets/[A-Za-z0-9_.-]+\.(?:png|webp|jpe?g|svg|gif)", url):
            raise ValueError("Unexpected contest image URL")
        relative = mapping.get(url)
        if not relative or not (board / "data" / relative).is_file():
            raw = download(config["asset_source"].rstrip("/") + url, 6 * 1024 * 1024)
            extension = url.rsplit(".", 1)[1].lower()
            relative = "assets/" + digest(raw)[:24] + "." + extension
            atomic_write(board / "data" / relative, raw)
            mapping[url] = relative
        if not re.fullmatch(r"assets/[a-f0-9]{24}\.[a-z]+", relative):
            raise ValueError("Unexpected cached image path")
        value["contest"][name] = {"url": config["base_path"] + "data/" + relative}
    atomic_write(map_path, mapping)
    return value


def refresh(board=BOARD):
    board = Path(board)
    config = json.loads((board / "config.json").read_text())
    require_release_window(config)
    if "domjudge_api" in config:
        from domjudge_archive import refresh_direct
        return refresh_direct(board, config, localize_images)
    source = config["archive_source"]
    # The recorder publishes atomic files. Retry a hash mismatch if it advances
    # between downloading its manifest and the corresponding snapshot.
    last = None
    for attempt in range(4):
        try:
            remote = json.loads(download(urljoin(source, "manifest.json")))
            if remote.get("contest_id") != config["contest_id"]:
                raise ValueError("Archive source belongs to another contest")
            frozen_raw = download(urljoin(source, "frozen.json"))
            if digest(frozen_raw) != remote["frozen"]["sha256"]:
                raise ValueError("Archive advanced while downloading")
            encrypted_raw = download(urljoin(source, "final.enc.json")) if remote.get("final") else None
            if encrypted_raw is not None and digest(encrypted_raw) != remote["final"]["sha256"]:
                raise ValueError("Encrypted archive advanced while downloading")
            break
        except (ValueError, OSError) as error:
            last = error
            if attempt == 3:
                raise RuntimeError("Could not fetch a consistent archive; previous published data retained") from None
            time.sleep(.5)
    path = board / "data/manifest.json"
    previous = json.loads(path.read_text()) if path.exists() else {}
    frozen = localize_images(json.loads(frozen_raw), board, config)
    if previous.get("final") and previous["frozen"]["source_sha256"] != remote["frozen"]["sha256"]:
        existing_frozen = json.loads((board / "data/frozen.json").read_text())
        if digest(without_problem_colors(existing_frozen)) != digest(without_problem_colors(frozen)):
            raise ValueError("Published frozen snapshot changed; review before replacing it")
    published_final = copy.deepcopy(previous.get("final"))
    if published_final:
        final_path = board / "data" / published_final["file"]
        original_final = json.loads(final_path.read_text())
        repaired_final = restore_problem_colors(original_final, frozen)
        if digest(repaired_final) != digest(original_final):
            atomic_write(final_path, repaired_final)
            published_final["sha256"] = digest(repaired_final)
            published_final["metadata_updated_at"] = absolute(time.time())
    manifest = {"format": "xcpcio-pages-v1", "contest_id": config["contest_id"], "release_validated": True,
                "frozen": {"file": "frozen.json", "sha256": digest(frozen),
                           "source_sha256": remote["frozen"]["sha256"],
                           "captured_at": remote["frozen"]["captured_at"],
                           "locked": remote["frozen"]["locked"],
                           "reconstructed": remote["frozen"]["reconstructed"]},
                "final": published_final}
    atomic_write(board / "data/frozen.json", frozen)
    if encrypted_raw is not None:
        atomic_write(board / "archives/final.enc.json", encrypted_raw)
    atomic_write(path, manifest)
    return manifest


def publish_final(board=BOARD, encoded_key=None):
    board = Path(board)
    # Validate the key before any download or public write.
    key = decode_key(encoded_key if encoded_key is not None else os.environ.get("BOARD_ARCHIVE_KEY", ""))
    config = json.loads((board / "config.json").read_text())
    manifest = json.loads((board / "data/manifest.json").read_text())
    if "domjudge_api" in config and not manifest["frozen"].get("locked"):
        raise PublicationPending("DOMjudge 仍在封榜，暂时无法发布最终成绩")
    guard = dict(config)
    if manifest.get("release_validated"):
        guard.pop("state_source", None)
    require_release_window(guard)
    archive = board / "archives/final.enc.json"
    if not archive.exists():
        raise ValueError("解榜数据尚未归档；比赛结束并实际解榜后，先运行 update")
    value, metadata = decrypt_archive(json.loads(archive.read_text()), key, config["contest_id"])
    if metadata["frozen_sha256"] != manifest["frozen"]["source_sha256"]:
        raise ValueError("Final archive does not match the preserved frozen snapshot")
    if time.time() < metadata["contest_end_time"]:
        raise ValueError("Contest has not ended")
    value = localize_images(value, board, config)
    atomic_write(board / "data/final.json", value)
    manifest["final"] = {"file": "final.json", "sha256": digest(value),
                         "captured_at": metadata["captured_at"], "published_at": absolute(time.time())}
    atomic_write(board / "data/manifest.json", manifest)
    return manifest


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("update", "publish-final"))
    args = parser.parse_args()
    if args.action == "update":
        value = refresh()
        print("Updated frozen snapshot; unpublished final data remains encrypted.")
    else:
        # Refresh when the server is available; an already-backed-up encrypted
        # archive can still be published after the source server is retired.
        try:
            refresh()
        except (RuntimeError, OSError):
            if not (BOARD / "archives/final.enc.json").exists():
                raise
        value = publish_final()
        print("Explicitly published final snapshot; original frozen snapshot preserved.")


if __name__ == "__main__":
    main()
