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


def build(board, output, package=None, *, public_base=None, logos=None, home=None, standalone_resolver=False):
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
    standings_only = config.get("standings_only", False)
    render_app(output, raw, base, config["contest_name"] + " · 历史榜单", standings_only=standings_only,
               official_first_solves_only=config.get("official_first_solves_only", False),
               standalone_resolver=standalone_resolver)
    for variant in ("frozen", "final"):
        item = manifest.get(variant)
        if not item:
            continue
        source = board / "data" / item["file"]
        snapshot = source.read_bytes()
        if digest(snapshot) != item["sha256"]:
            raise ValueError("Snapshot checksum mismatch")
        if base != config["base_path"] or logos:
            # Only the display copy changes. Keep authenticated source_sha256 in Git.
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
    runtime = {"base": base, "home": home or base, "manifest": manifest}
    if standings_only:
        runtime["standingsOnly"] = True
        with (output / "archive.css").open("a") as style:
            style.write("table.standings [cursor-pointer] { cursor: default; }\n")
    (output / "runtime-config.js").write_text("window.BOARD_ARCHIVE="+json.dumps(runtime,ensure_ascii=False)+";\n"+
                                               (board / "web/runtime.js").read_text())
    print("Built official XCPCIO archive at", output, "with", [v for v in ("frozen", "final") if manifest.get(v)])


def render_app(output, raw, base, title, *, standings_only=False, official_first_solves_only=False,
               standalone_resolver=False):
    if not base.startswith("/") or not base.endswith("/") or ".." in base:
        raise ValueError("Invalid Pages base path")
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
    apply_contest_state(output, standings_only=standings_only, official_first_solves_only=official_first_solves_only,
                        standalone_resolver=standalone_resolver)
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
            text = text.replace("</head>", '<link rel="stylesheet" href="'+base+'archive.css?v=5"></head>')
            text = text.replace("<title>Board - XCPCIO</title>", "<title>"+html.escape(title)+"</title>")
        path.write_text(text)
    (output / ".nojekyll").touch()


def school_rules(snapshot, slug):
    stars = {"2025hzaupc": "observers", "2026hzaupc": "guest"}
    if slug not in stars:
        return
    contest = snapshot["contest"]
    contest["medal"] = {"all": {"gold": 5, "silver": 10, "bronze": 15}}
    group = contest["group"]
    old = stars[slug]
    del group[old]
    group["unofficial"] = "打星选手"
    if slug == "2025hzaupc":
        group["participants"] = "正式选手"
    for team in snapshot["teams"]:
        team["group"] = ["unofficial" if g == old else g for g in team["group"]]


def validate_final_table(snapshot):
    """Accept only public fields and independently verify each printed score."""
    contest = snapshot["contest"]
    if (set(snapshot) != {"contest", "teams", "submissions", "standings_only"}
            or snapshot["standings_only"] is not True or snapshot["submissions"] != []
            or project(snapshot)["contest"] != contest):
        raise ValueError("Invalid final-only contest")
    orgs = {o["id"] for o in contest["organizations"]}
    duration = contest["end_time"] - contest["start_time"]
    last_id, last_score, last_place = "", None, 0
    for index, team in enumerate(snapshot["teams"], 1):
        if (set(team) != {"id", "name", "group", "organization_id", "standing"}
                or team["organization_id"] not in orgs or not team["group"]
                or not set(team["group"]) <= set(contest["group"]) or team["id"] <= last_id):
            raise ValueError("Invalid team in final table")
        result = team["standing"]
        cells = result["cells"]
        if (set(result) != {"place", "solved", "penalty", "cells"} or not any(cells)
                or len(cells) != len(contest["problems"])):
            raise ValueError("Incomplete row in final table")
        solved = penalty = 0
        for cell in cells:
            if cell is None:
                continue
            if (set(cell) != {"attempts", "minute", "first"} or type(cell["first"]) is not bool
                    or type(cell["attempts"]) is not int or cell["attempts"] < 1):
                raise ValueError("Invalid attempt count")
            minute = cell["minute"]
            if minute is None and not cell["first"]:
                continue
            if type(minute) is not int or not 0 <= minute * 60 < duration:
                raise ValueError("Invalid solve minute")
            solved += 1
            penalty += minute + (cell["attempts"] - 1) * contest["penalty"] // 60
        score = (-solved, penalty)
        if ((solved, penalty) != (result["solved"], result["penalty"])
                or (last_score is not None and score < last_score)
                or (result["place"] != index and not (last_score == score and result["place"] == last_place))):
            raise ValueError("Final standings do not match the printed result")
        last_score, last_place, last_id = score, result["place"], team["id"]


def prepare_history(board, folder, slug, checksum, base):
    """Build from a reviewed public all-in-one file. Never copy raw exports."""
    raw = (board / "history" / (slug + ".json")).read_bytes()
    if digest(raw) != checksum:
        raise ValueError(f"Unreviewed historical snapshot: {slug}")
    snapshot = json.loads(raw)
    contest = snapshot["contest"]
    standings_only = snapshot.get("standings_only", False)
    if standings_only:
        validate_final_table(snapshot)
    elif project(snapshot) != snapshot:
        raise ValueError(f"Unexpected historical fields: {slug}")
    if contest["freeze_time"] != contest["end_time"] or contest["end_time"] > time.time():
        raise ValueError(f"Expected a finished public contest: {slug}")
    if not snapshot["teams"] or not contest["problems"] or any(s["status"] == "PENDING" for s in snapshot["submissions"]):
        raise ValueError(f"Incomplete historical snapshot: {slug}")
    if any(k in contest for k in ("banner", "logo")):
        raise ValueError("Historical images must be reviewed and localized first")
    school_rules(snapshot, slug)
    config = {"base_path": base, "contest_name": contest["contest_name"], "contest_id": slug}
    if standings_only:
        config["standings_only"] = True
        contest["status_time_display"] = {"correct": True, "pending": False, "incorrect": False}
    raw = dumps(snapshot)
    manifest = {"format": "xcpcio-pages-v1", "contest_id": slug, "frozen": None,
                "final": {"file": "final.json", "sha256": digest(raw)}}
    (folder / "data").mkdir(parents=True)
    (folder / "config.json").write_bytes(dumps(config))
    (folder / "data/manifest.json").write_bytes(dumps(manifest))
    (folder / "data/final.json").write_bytes(raw)
    shutil.copytree(board / "web", folder / "web")


def badge(file):
    """Present the original PDF/DOMjudge asset on a transparent SVG canvas."""
    # Clip the paper outside each seal, keeping its white lettering intact.
    # Exceptions are measured against the 100x100 viewBox of the source.
    bounds = {
        "CQCST": (49.2, 51.6, 40, 40), "WHPU": (49.2, 49.2, 49, 49),
        "HUST": (49.7, 51.3, 45.7, 34.7),
    }
    if file.parent.parent.name == "2025hzaupc":
        bounds.update({
            "CCNU": (49.7, 50.5, 49, 49), "CUG": (50, 50.3, 46, 46),
            "HZAU": (50.6, 51.3, 44.8, 44.8), "JHUN": (50.3, 49.7, 48.6, 49),
            "SCMU": (50.3, 49.7, 47.4, 47.4), "WIT": (50.6, 50.5, 49.4, 49.4),
            "WUST": (49.4, 49.5, 48.3, 48.6),
        })
    if file.parent.parent.name == "2026hzaupc":
        bounds["WUT"] = (50, 50.3, 48.4, 48.6)
    x, y, rx, ry = bounds.get(file.stem, (50, 50, 49.7, 49.7))
    shape = f'<ellipse cx="{x}" cy="{y}" rx="{rx}" ry="{ry}"/>'
    effect = ""
    if file.stem in {"COI", "DEEPSEEK", "WHXY", "OPENAI"}:
        # Non-round marks. Suppress paper at the edge and on the open field.
        shape = '<rect x="0.6" y="0.8" width="98.8" height="98.6" rx="2"/>'
        effect = 'filter="url(#paper)"'
    # The 2025 special entry was printed over the yellow guest-row background.
    alpha = "-1 -1 0 1.5 0" if file.stem == "OPENAI" else "-1.4 -1.4 -1.4 4.0 0"
    data = base64.b64encode(file.read_bytes()).decode()
    return f"""<svg xmlns="http://www.w3.org/2000/svg" xmlns:xlink="http://www.w3.org/1999/xlink"
    width="200" height="200" viewBox="0 0 100 100">
  <defs>
    <filter id="paper" color-interpolation-filters="sRGB">
      <feColorMatrix type="matrix" values="1 0 0 0 0  0 1 0 0 0  0 0 1 0 0  {alpha}"/>
    </filter>
    <clipPath id="field">{shape}</clipPath>
  </defs>
  <image width="100" height="100" preserveAspectRatio="none" clip-path="url(#field)" {effect}
         xlink:href="data:image/{file.suffix[1:]};base64,{data}"/>
</svg>"""


def copy_logos(source, destination, prefix, *, oval=None):
    logos = {}
    for file in sorted(source.glob("*")):
        if not re.fullmatch(r"[A-Za-z0-9_-]+\.(?:png|jpeg|webp)", file.name) or file.is_symlink():
            raise ValueError(f"Unexpected logo: {file.name}")
        if file.stem in logos:
            raise ValueError(f"Duplicate organization: {file.stem}")
        destination.mkdir(parents=True, exist_ok=True)
        if file.suffix == ".jpeg" or file.stem in {"CQCST", "WHPU", "WUT", "XZYZ"}:
            name = file.stem + ".svg"
            original = oval if oval and file.stem == "HUST" else file
            (destination / name).write_text(badge(original))
        else:
            name = file.name
            shutil.copyfile(file, destination / name)
        logos[file.stem] = prefix + name
    return logos


def build_index(board, staged, root, default, slugs):
    # Read public output only. In particular, never examine encrypted archives
    # or add a contest still behind the publication gate.
    entries = []
    for slug in slugs:
        data = staged / slug / "data"
        if not (data / "manifest.json").exists():
            continue
        manifest = json.loads((data / "manifest.json").read_bytes())
        item = manifest["final"] or manifest["frozen"]
        contest = json.loads((data / item["file"]).read_bytes())["contest"]
        config = {k: contest[k] for k in ("contest_name", "start_time", "end_time", "freeze_time", "penalty")}
        if slug in {"2025hzaupc", "2026hzaupc"}:
            config["logo"] = next(o["logo"] for o in contest["organizations"] if o["id"] == "HZAU")
        elif contest.get("logo") or contest.get("banner"):
            config["logo"] = contest.get("logo") or contest["banner"]
        year = slug[:4]
        entries.append({"config": config, "board_link": f"/{year}/{slug}"})
        # Year pages must survive a direct visit or a reload on GitHub Pages.
        (staged / year).mkdir(exist_ok=True)
        shutil.copyfile(staged / "index.html", staged / year / "index.html")
    whfpc = next((entry["config"].get("logo") for entry in entries
                  if entry["board_link"].endswith("/2026whfpc")), None)
    if whfpc:
        for entry in entries:
            if entry["board_link"].endswith("whfpc"):
                entry["config"]["logo"] = whfpc
    index = staged / "data/index"
    index.mkdir(parents=True, exist_ok=True)
    (index / "contest_list.json").write_bytes(dumps(entries))
    settings = {"base": root, "default": default}
    (staged / "runtime-config.js").write_text(
        "window.BOARD_INDEX=" + json.dumps(settings) + ";\n" + (board / "web/index.js").read_text())
    shutil.copyfile(board / "web/index.css", staged / "archive.css")


def build_resolver(board, staged, slug):
    """Bundle a contest's standalone replay without changing its XCPCIO snapshots."""
    source = board / "resolvers" / slug
    contest = staged / slug
    if not source.is_dir() or not (contest / "data/manifest.json").is_file():
        return
    template = (source / "index.template.html").read_text(encoding="utf-8")
    script = (source / "resolver.js").read_text(encoding="utf-8")
    # Keep JSON inside the data script even if a future caption contains HTML.
    replay = (source / "replay.json").read_text(encoding="utf-8").replace("<", r"\u003c")
    page = template.replace("@@RESOLVER@@", script).replace("@@REPLAY@@", replay)
    target = contest / "resolver"
    target.mkdir()
    (target / "index.html").write_text(page, encoding="utf-8", newline="\n")


def build_site(board, output, package=None):
    board, output = Path(board), Path(output)
    catalog = json.loads((board / "contests.json").read_text())
    default, history = catalog["default"], catalog["history"]
    if default in history or not all(re.fullmatch(r"[0-9]{4}[a-z0-9-]+", x) for x in [default, *history]):
        raise ValueError("Invalid or duplicate contest directory")
    resolvers = [slug for slug in [default, *history] if (board / "resolvers" / slug).is_dir()]
    root = json.loads((board / "config.json").read_text())["base_path"]
    with tempfile.TemporaryDirectory(dir=output.parent if output.parent.is_dir() else None) as temp:
        scratch = Path(temp)
        staged = scratch / "site"
        raw = Path(package).read_bytes() if package else download(PACKAGE_URL)
        render_app(staged, raw, root, "ICPC Series Competition Leaderboard - XCPCIO")
        logos = copy_logos(board / "logos", staged / "logos", root + "logos/")
        build(board, staged / default, raw, public_base=root + default + "/", logos=logos, home=root,
              standalone_resolver=default in resolvers)
        for slug, checksum in history.items():
            if checksum is None:
                continue
            folder = scratch / slug
            prepare_history(board, folder, slug, checksum, root + slug + "/")
            # The 2026 PDF stretched HUST vertically. Both editions use the 2025 oval.
            oval = board / "history/2025hzaupc/logos/HUST.jpeg" if slug == "2026hzaupc" else None
            local = copy_logos(board / "history" / slug / "logos", staged / "logos" / slug,
                               root + "logos/" + slug + "/", oval=oval)
            if slug.endswith("whfpc"):
                local = {**logos, **local}
            build(folder, staged / slug, raw, logos=local, home=root, standalone_resolver=slug in resolvers)
        build_index(board, staged, root, default, [default, *history])
        for slug in resolvers:
            build_resolver(board, staged, slug)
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
