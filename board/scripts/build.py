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
from pathlib import Path

from archive_lib import digest, dumps
from update import BOARD, PublicationPending, download, refresh, require_release_window

VERSION = "0.104.1"
INTEGRITY = "5vWocoAPdNGD20ts5/kCrfpP+Z+LGL62r6t6XHFH18PaXuOtS9zQnPAo4QxgZIoe4fvWFAJPEeKBkYlcT21fEg=="
PACKAGE_URL = "https://registry.npmjs.org/@xcpcio/board-app/-/board-app-0.104.1.tgz"
CDN = f"https://cdn.jsdelivr.net/npm/@xcpcio/board-app@{VERSION}/dist"


def build(board, output, package=None):
    board, output = Path(board), Path(output)
    config = json.loads((board / "config.json").read_text())
    base = config["base_path"]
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
            '<h1>历史榜单准备中</h1><p>正式比赛数据将在 12 月 12 日 18:30、确认比赛结束后发布。</p>'
            '<p>封榜版将公开展示；解榜版由管理员另行手动发布。</p><p><a href="'+html.escape(config["workflow_url"])+ '">管理更新</a></p></html>')
        print("Built preparation page only; no formal contest data was published.")
        return
    if not (board / "data/manifest.json").exists():
        refresh(board)
    manifest = json.loads((board / "data/manifest.json").read_text())
    raw = Path(package).read_bytes() if package else download(PACKAGE_URL)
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
            text = text.replace("</head>", '<link rel="stylesheet" href="'+base+'archive.css"></head>')
            text = text.replace("<title>Board - XCPCIO</title>", "<title>"+html.escape(config["contest_name"])+" · 历史榜单</title>")
            text = re.sub(r"<body\b[^>]*>", lambda match: match.group(0) +
                          '<div id="archive-controls" aria-label="榜单版本"></div>', text, count=1)
        path.write_text(text)
    for variant in ("frozen", "final"):
        item = manifest.get(variant)
        if not item:
            continue
        source = board / "data" / item["file"]
        if digest(source.read_bytes()) != item["sha256"]:
            raise ValueError("Snapshot checksum mismatch")
        target = output / "data" / item["file"]
        target.parent.mkdir(exist_ok=True)
        shutil.copyfile(source, target)
    if (board / "data/assets").exists():
        shutil.copytree(board / "data/assets", output / "data/assets")
    (output / "data/manifest.json").write_bytes(dumps(manifest))
    (output / "archive.css").write_bytes((board / "web/archive.css").read_bytes())
    runtime = {"base": base, "manifest": manifest, "workflow": config["workflow_url"]}
    (output / "runtime-config.js").write_text("window.BOARD_ARCHIVE="+json.dumps(runtime,ensure_ascii=False)+";\n"+
                                               (board / "web/runtime.js").read_text())
    (output / ".nojekyll").touch()
    print("Built official XCPCIO archive at", output, "with", "two public versions" if manifest.get("final") else "only the public frozen version")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, default=BOARD.parent / "dist/board")
    parser.add_argument("--package", type=Path)
    args = parser.parse_args()
    build(BOARD, args.output, args.package)


if __name__ == "__main__":
    main()
