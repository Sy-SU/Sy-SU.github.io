"""Build the official XCPCIO app under /board/, with public snapshots only."""
import argparse
import base64
import hashlib
import html
import io
import json
import re
import shutil
import tarfile
import tempfile
import time
from pathlib import Path

from archive_lib import digest, dumps, project
from contest_state import apply_contest_state
from update import BOARD, PublicationPending, download, refresh, require_release_window

VERSION = "0.104.1"
INTEGRITY = "5vWocoAPdNGD20ts5/kCrfpP+Z+LGL62r6t6XHFH18PaXuOtS9zQnPAo4QxgZIoe4fvWFAJPEeKBkYlcT21fEg=="
PACKAGE_URL = "https://registry.npmjs.org/@xcpcio/board-app/-/board-app-0.104.1.tgz"
CDN = f"https://cdn.jsdelivr.net/npm/@xcpcio/board-app@{VERSION}/dist"


def build(board, output, package=None, *, public_base=None, logos=None):
    board, output = Path(board), Path(output)
    config = json.loads((board / "config.json").read_text())
    base = public_base or config["base_path"]
    if not base.startswith("/") or not base.endswith("/") or ".." in base:
        raise ValueError("Invalid Pages base path")
    manifest_path = board / "data/manifest.json"
    existing = json.loads(manifest_path.read_text()) if manifest_path.exists() else {}
    guard = dict(config)
    if existing.get("release_validated"):
        guard.pop("state_source", None)
    try:
        require_release_window(guard)
    except (PublicationPending, OSError):
        if output.exists():
            shutil.rmtree(output)
        output.mkdir(parents=True)
        (output / "index.html").write_text('<!doctype html><html lang="zh-CN"><meta charset="utf-8">'
            '<meta name="viewport" content="width=device-width,initial-scale=1"><title>历史榜单准备中</title>'
            '<style>body{font:16px/1.8 system-ui,sans-serif;max-width:620px;margin:15vh auto;padding:24px;color:#334155}a{color:#0369a1}</style>'
            '<h1>历史榜单准备中</h1><p>正式比赛数据将在 12 月 12 日 18:30、确认比赛结束后发布。</p></html>')
        print("Built preparation page only; no formal contest data was published.")
        return
    if not (board / "data/manifest.json").exists():
        refresh(board)
    manifest = json.loads((board / "data/manifest.json").read_text())
    raw = package if isinstance(package, bytes) else (Path(package).read_bytes() if package else download(PACKAGE_URL))
    if base64.b64encode(hashlib.sha512(raw).digest()).decode() != INTEGRITY:
        raise ValueError("Official XCPCIO package integrity mismatch")
    if output.exists():
        shutil.rmtree(output)
    output.mkdir(parents=True)
    with tarfile.open(fileobj=io.BytesIO(raw), mode="r:gz") as archive:
        for entry in archive.getmembers():
            if entry.name.startswith("package/dist/"):
                name = entry.name[len("package/dist/"):]
            elif entry.name == "package/LICENSE":
                name = "LICENSE.txt"
            else:
                continue
            if not entry.isfile():
                continue
            relative = Path(name)
            if relative.is_absolute() or ".." in relative.parts:
                raise ValueError("Unexpected package path")
            target = output / relative
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(archive.extractfile(entry).read())
    apply_contest_state(output)
    for path in output.rglob("*"):
        if path.suffix not in (".html", ".js", ".css"):
            continue
        text = path.read_text().replace(CDN, base.rstrip("/"))
        if path.suffix == ".html":
            text = text.replace("<!--!xcpcio-runtime-config-->",
                '<!--!xcpcio-runtime-config--><script src="'+base+'runtime-config.js"></script>')
            for key, value in {"__BASE_URL__": base, "__DATA_HOST__": base + "data/", "__DATA_REGION__": "CN",
                               "__DEFAULT_LANG__": "zh-CN", "__REFETCH_INTERVAL__": 60000}.items():
                text = text.replace(key, json.dumps(value))
            text = text.replace("</head>", '<link rel="stylesheet" href="'+base+'archive.css?v=3"></head>')
            text = text.replace("<title>Board - XCPCIO</title>", "<title>"+html.escape(config["contest_name"])+" · 历史榜单</title>")
        path.write_text(text)
    for variant in ("frozen", "final"):
        item = manifest.get(variant)
        if not item:
            continue
        source = board / "data" / item["file"]
        snapshot = source.read_bytes()
        if digest(snapshot) != item["sha256"]:
            raise ValueError("Snapshot checksum mismatch")
        if base != config["base_path"] or logos:
            # Preserve the archived bytes and the authenticated source_sha256 in Git.
            # Only images in the build output need the new contest prefix.
            value = json.loads(snapshot)
            prefix = config["base_path"] + "data/assets/"
            for kind in ("banner", "logo"):
                image = value["contest"].get(kind)
                if image and image["url"].startswith(prefix):
                    image["url"] = base + "data/assets/" + image["url"][len(prefix):]
            for org in value["contest"].get("organizations", []):
                url = (logos or {}).get(str(org["id"]))
                if url:
                    org["logo"] = {"url": url}
            snapshot = dumps(value)
            item["sha256"] = digest(snapshot)
        target = output / "data" / item["file"]
        target.parent.mkdir(exist_ok=True)
        target.write_bytes(snapshot)
    if (board / "data/assets").exists():
        shutil.copytree(board / "data/assets", output / "data/assets")
    (output / "data/manifest.json").write_bytes(dumps(manifest))
    (output / "archive.css").write_bytes((board / "web/archive.css").read_bytes())
    runtime = {"base": base, "manifest": manifest}
    (output / "runtime-config.js").write_text("window.BOARD_ARCHIVE="+json.dumps(runtime,ensure_ascii=False)+";\n"+
                                               (board / "web/runtime.js").read_text())
    (output / ".nojekyll").touch()
    print("Built official XCPCIO archive at", output, "with", [v for v in ("frozen", "final") if manifest.get(v)])


def prepare_history(board, folder, slug, checksum, base):
    """Build from a reviewed public all-in-one file. Never copy raw exports."""
    raw = (board / "history" / (slug + ".json")).read_bytes()
    if digest(raw) != checksum:
        raise ValueError(f"Unreviewed historical snapshot: {slug}")
    snapshot = json.loads(raw)
    contest = snapshot["contest"]
    if project(snapshot) != snapshot or contest["freeze_time"] != contest["end_time"] or contest["end_time"] > time.time():
        raise ValueError(f"Expected a finished public contest: {slug}")
    if not snapshot["teams"] or not contest["problems"] or any(s["status"] == "PENDING" for s in snapshot["submissions"]):
        raise ValueError(f"Incomplete historical snapshot: {slug}")
    if any(k in contest for k in ("banner", "logo")):
        raise ValueError("Historical images must be reviewed and localized first")
    config = {"base_path": base, "contest_name": contest["contest_name"], "contest_id": slug}
    manifest = {"format": "xcpcio-pages-v1", "contest_id": slug, "frozen": None,
                "final": {"file": "final.json", "sha256": checksum}}
    (folder / "data").mkdir(parents=True)
    (folder / "config.json").write_bytes(dumps(config))
    (folder / "data/manifest.json").write_bytes(dumps(manifest))
    (folder / "data/final.json").write_bytes(raw)
    shutil.copytree(board / "web", folder / "web")


def copy_logos(source, destination, prefix):
    logos = {}
    for file in sorted(source.glob("*")):
        if not re.fullmatch(r"[A-Za-z0-9_-]+\.(?:png|jpeg|webp)", file.name) or file.is_symlink():
            raise ValueError(f"Unexpected logo: {file.name}")
        if file.stem in logos:
            raise ValueError(f"Duplicate organization: {file.stem}")
        logos[file.stem] = prefix + file.name
        destination.mkdir(parents=True, exist_ok=True)
        shutil.copyfile(file, destination / file.name)
    return logos


def build_site(board, output, package=None):
    board, output = Path(board), Path(output)
    catalog = json.loads((board / "contests.json").read_text())
    default, history = catalog["default"], catalog["history"]
    if default in history or not all(re.fullmatch(r"[0-9]{4}[a-z0-9-]+", x) for x in [default, *history]):
        raise ValueError("Invalid or duplicate contest directory")
    root = json.loads((board / "config.json").read_text())["base_path"]
    with tempfile.TemporaryDirectory(dir=output.parent if output.parent.is_dir() else None) as temp:
        scratch = Path(temp)
        staged = scratch / "site"
        raw = Path(package).read_bytes() if package else download(PACKAGE_URL)
        logos = copy_logos(board / "logos", staged / "logos", root + "logos/")
        build(board, staged / default, raw, public_base=root + default + "/", logos=logos)
        for slug, checksum in history.items():
            if checksum is None:
                continue
            folder = scratch / slug
            prepare_history(board, folder, slug, checksum, root + slug + "/")
            local = copy_logos(board / "history" / slug / "logos", staged / "logos" / slug, root + "logos/" + slug + "/")
            build(folder, staged / slug, raw, logos=local)
        (staged / "index.html").write_text(
            '<!doctype html><html lang="zh-CN"><meta charset="utf-8"><title>XCPCIO</title>'
            f'<script>location.replace("./{default}/"+location.search+location.hash)</script>'
            f'<a href="./{default}/">打开榜单</a></html>')
        (staged / ".nojekyll").touch()
        output.parent.mkdir(parents=True, exist_ok=True)
        if output.exists():
            shutil.rmtree(output)
        shutil.move(str(staged), str(output))


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=BOARD.parent / "dist/board")
    parser.add_argument("--package", type=Path)
    args = parser.parse_args()
    build_site(BOARD, args.output, args.package)


if __name__ == "__main__":
    main()
