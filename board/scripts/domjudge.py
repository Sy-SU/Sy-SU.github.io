"""Read a CLICS contest using the same scoring conversion as the live XCPCIO board."""
import base64
import json
import math
import os
import re
from datetime import datetime
import time
from urllib.error import HTTPError, URLError
from urllib.parse import parse_qsl, quote, urlencode, urljoin, urlsplit
from urllib.request import HTTPRedirectHandler, ProxyHandler, Request, build_opener

COLLECTIONS = ("groups", "teams", "organizations", "problems", "judgement-types")
COLORS = ["#ef4444", "#f59e0b", "#10b981", "#3b82f6", "#a855f7", "#ec4899", "#06b6d4"]
REJECTED = {
    "WA": "WRONG_ANSWER", "TLE": "TIME_LIMIT_EXCEEDED", "MLE": "MEMORY_LIMIT_EXCEEDED",
    "OLE": "OUTPUT_LIMIT_EXCEEDED", "RTE": "RUNTIME_ERROR", "RE": "REJECTED", "NO": "NO_OUTPUT",
}


def seconds(value) -> float:
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        result = float(value)
    elif isinstance(value, str) and (match := re.fullmatch(r"(-?)(\d+):([0-5]\d):([0-5]\d(?:\.\d+)?)", value)):
        sign, hours, minutes, secs = match.groups()
        result = (int(hours) * 3600 + int(minutes) * 60 + float(secs)) * (-1 if sign else 1)
    else:
        raise ValueError("Invalid CLICS relative time")
    if not math.isfinite(result):
        raise ValueError("CLICS relative time must be finite")
    return result


def epoch(value) -> float:
    parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if parsed.tzinfo is None:
        raise ValueError("CLICS absolute time is missing its timezone")
    return parsed.timestamp()


def penalty_seconds(value):
    # CLICS 2023-06 uses numeric minutes; CLICS 2026-01 uses RELTIME.
    result = seconds(value) if isinstance(value, str) and ":" in value else float(value) * 60
    if not math.isfinite(result) or result < 0:
        raise ValueError("Invalid contest penalty time")
    return result


class MetadataChanged(ValueError):
    pass


def judgement_key(item, start):
    timestamp = epoch(item["start_time"]) if item.get("start_time") else start + seconds(item["start_contest_time"])
    return timestamp, str(item["id"])


def convert(metadata, submissions, judgements, state, *, now=None, unofficial_ids=frozenset()):
    now = time.time() if now is None else now
    contest = metadata["contest"]
    if contest.get("scoreboard_type", "pass-fail") != "pass-fail" or contest.get("runtime_as_score_tiebreaker"):
        raise ValueError("Unsupported DOMjudge scoring rules")
    if not contest.get("start_time"):
        raise ValueError("DOMjudge start time is unset or countdown is paused")
    start = epoch(contest["start_time"])
    duration = seconds(contest["duration"])
    frozen = seconds(contest.get("scoreboard_freeze_duration") or 0)
    if duration <= 0 or not 0 <= frozen <= duration:
        raise ValueError("Invalid contest or freeze duration")
    started = bool(state.get("started")) and start <= now
    thawed = bool(state.get("thawed") and epoch(state["thawed"]) <= now)
    freeze_at = epoch(state["frozen"]) if state.get("frozen") else start + duration - frozen
    cutoff = duration if thawed else max(0, min(duration, freeze_at - start))

    group_key = lambda gid: "unofficial" if str(gid) in unofficial_ids else str(gid)
    groups = {str(item["id"]): item for item in metadata["groups"]}
    hidden_teams, all_teams, public_teams = set(), set(), []
    for item in metadata["teams"]:
        tid = str(item["id"])
        all_teams.add(tid)
        gids = [str(gid) for gid in (item.get("group_ids") or [])]
        if item.get("hidden") or any(groups.get(gid, {}).get("hidden") for gid in gids):
            hidden_teams.add(tid)
            continue
        team = {"id": tid, "name": item.get("display_name") or item["name"],
                "group": list(dict.fromkeys(group_key(gid) for gid in gids))}
        if item.get("organization_id") is not None:
            team["organization_id"] = str(item["organization_id"])
        public_teams.append(team)

    problems = []
    all_problems = {str(item["id"]) for item in metadata["problems"]}
    hidden_problems = {str(item["id"]) for item in metadata["problems"] if item.get("hidden")}
    for index, item in enumerate(sorted(metadata["problems"], key=lambda p: (p.get("ordinal", 0), str(p["id"])))):
        if str(item["id"]) in hidden_problems:
            continue
        color = item.get("rgb") or COLORS[index % len(COLORS)]
        if not re.fullmatch(r"#[0-9a-fA-F]{6}", color):
            color = COLORS[index % len(COLORS)]
        brightness = sum(int(color[pos:pos + 2], 16) * weight for pos, weight in ((1, .299), (3, .587), (5, .114)))
        problem = {"id": str(item["id"]), "label": item["label"],
                   "balloon_color": {"background_color": color, "color": "#000000" if brightness > 160 else "#ffffff"}}
        # Do not publish jury-visible problem names before the contest starts.
        if started and item.get("name"):
            problem["name"] = item["name"]
        problems.append(problem)

    types = {str(item["id"]): item for item in metadata["judgement-types"]}
    current = {}
    for item in judgements:
        if item.get("valid") is False:
            continue
        sid = str(item["submission_id"])
        if sid not in current or judgement_key(item, start) > judgement_key(current[sid], start):
            current[sid] = item

    public_submissions = []
    for item in submissions if started else []:
        # CLICS 2026-01 also exposes non-team jury/account submissions.
        if item.get("team_id") is None:
            continue
        tid, pid, sid = str(item["team_id"]), str(item["problem_id"]), str(item["id"])
        if tid not in all_teams or pid not in all_problems:
            raise MetadataChanged("Team/problem metadata changed during polling")
        if tid in hidden_teams or pid in hidden_problems:
            continue
        timestamp = seconds(item["contest_time"])
        if timestamp < 0 or timestamp >= duration:
            continue
        verdict = "PENDING"
        judgement = current.get(sid)
        if timestamp < cutoff and judgement and (judgement.get("end_time") or judgement.get("end_contest_time")):
            kind = judgement.get("judgement_type_id")
            if kind is not None:
                detail = types[str(kind)]
                if detail["solved"]:
                    verdict = "ACCEPTED"
                elif detail["penalty"]:
                    verdict = REJECTED.get(str(kind), "REJECTED")
                else:
                    verdict = "COMPILATION_ERROR" if str(kind) == "CE" else "SKIPPED"
        record = {"id": sid, "team_id": tid, "problem_id": pid, "timestamp": timestamp, "status": verdict}
        if item.get("language_id"):
            record["language"] = str(item["language_id"])
        public_submissions.append(record)
    public_submissions.sort(key=lambda item: (item["timestamp"], item["id"]))

    org_ids = {item.get("organization_id") for item in public_teams}
    config = {
        "contest_name": contest.get("formal_name") or contest["name"],
        "start_time": start, "end_time": start + duration, "freeze_time": start + cutoff,
        "penalty": penalty_seconds(contest.get("penalty_time", 20)),
        "problems": problems,
        "group": {group_key(gid): item["name"] for gid, item in groups.items() if not item.get("hidden")},
        "organizations": [{"id": str(item["id"]), "name": item.get("formal_name") or item["name"]}
                          for item in metadata["organizations"] if str(item["id"]) in org_ids],
        "options": {"enable_organization": True, "calculation_of_penalty": "in_minutes", "submission_timestamp_unit": "second"},
    }
    return {"contest": config, "teams": public_teams, "submissions": public_submissions}


class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, *args, **kwargs):
        return None


class Api:
    def __init__(self, base, contest_id):
        self.base = base.rstrip("/")
        parsed = urlsplit(self.base)
        if parsed.scheme != "https" or not parsed.hostname or parsed.username or parsed.password or parsed.query or parsed.fragment:
            raise ValueError("DOMJUDGE_API_URL must be an HTTPS API base URL without credentials")
        self.cid = contest_id
        if not re.fullmatch(r"[A-Za-z0-9_][A-Za-z0-9_.-]*", self.cid):
            raise ValueError("Invalid DOMJUDGE_CONTEST_ID")
        username, password = os.environ.get("DOMJUDGE_USERNAME", ""), os.environ.get("DOMJUDGE_PASSWORD", "")
        if not username or not password:
            raise ValueError("Set both DOMJUDGE_USERNAME and DOMJUDGE_PASSWORD")
        self.auth = "Basic " + base64.b64encode(f"{username}:{password}".encode()).decode()
        self.timeout = float(os.environ.get("REQUEST_TIMEOUT", "15"))
        self.opener = build_opener(ProxyHandler({}), NoRedirect())

    def fetch(self, path, *, binary=False, include_inactive=False):
        url = urljoin(self.base + "/", path)
        parsed = urlsplit(url)
        if parsed.netloc != urlsplit(self.base).netloc or not url.startswith(self.base + "/"):
            raise ValueError("Refusing to send API credentials outside the configured API")
        if include_inactive:
            # DOMjudge's contest controller defaults to active contests, even for API readers.
            params = [(k, v) for k, v in parse_qsl(parsed.query, keep_blank_values=True) if k != "onlyActive"]
            params.append(("onlyActive", "false"))
            url = parsed._replace(query=urlencode(params)).geturl()
        headers = {"Accept": "image/*" if binary else "application/json", "Cache-Control": "no-cache", "User-Agent": "xcpcio-local-sync/1.0"}
        headers["Authorization"] = self.auth
        try:
            with self.opener.open(Request(url, headers=headers, method="GET"), timeout=self.timeout) as response:
                raw = response.read(6 * 1024 * 1024 + 1) if binary else response.read()
                if binary:
                    if len(raw) > 6 * 1024 * 1024:
                        raise ValueError("Contest banner is too large")
                    return raw, response.headers.get_content_type()
                return json.loads(raw)
        except HTTPError as error:
            if error.code in (401, 403):
                raise ValueError(f"DOMjudge denied read access (HTTP {error.code}). Check the reader secrets and permissions.") from None
            raise RuntimeError(f"{path}: HTTP {error.code}") from None
        except URLError as error:
            raise RuntimeError(f"{path}: connection failed ({error.reason})") from None

    def get(self, endpoint=""):
        path = f"contests/{quote(self.cid, safe='')}"
        return self.fetch(path + ("/" + endpoint if endpoint else ""),
                          include_inactive=endpoint in ("", "state"))
