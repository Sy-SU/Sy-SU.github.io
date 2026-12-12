"""Public snapshot projection and authenticated, private final archives."""
import base64
import copy
import hashlib
import json
import math
import os
from datetime import datetime, timezone
from pathlib import Path

FORMAT = "xcpcio-final-aesgcm-v1"


def dumps(value):
    return json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"), allow_nan=False).encode()


def digest(value):
    return hashlib.sha256(value if isinstance(value, bytes) else dumps(value)).hexdigest()


def absolute(stamp):
    return datetime.fromtimestamp(stamp, timezone.utc).isoformat()


def atomic_write(path, data, mode=0o644):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_name(path.name + ".next")
    fd = os.open(temporary, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, mode)
    try:
        os.fchmod(fd, mode)
        with os.fdopen(fd, "wb") as stream:
            stream.write(data if isinstance(data, bytes) else dumps(data))
            stream.flush()
            os.fsync(stream.fileno())
        temporary.replace(path)
    finally:
        temporary.unlink(missing_ok=True)


def numeric(value):
    if isinstance(value, bool) or not isinstance(value, (int, float)) or not math.isfinite(value):
        raise ValueError("Invalid contest timestamp")
    return value


def project(snapshot):
    """Never carry source-only fields or hidden verdicts into exported data."""
    source = snapshot["contest"]
    contest = {k: copy.deepcopy(source[k]) for k in
               ("contest_name", "start_time", "end_time", "freeze_time", "penalty", "group") if k in source}
    start, end, freeze = (numeric(contest[k]) for k in ("start_time", "end_time", "freeze_time"))
    if not start < end or not start <= freeze <= end:
        raise ValueError("Inconsistent contest times")
    contest["problems"] = []
    for item in source["problems"]:
        problem = {k: item[k] for k in ("id", "label", "name", "color") if k in item}
        if isinstance(item.get("balloon_color"), dict):
            problem["balloon_color"] = {k: item["balloon_color"][k]
                                        for k in ("background_color", "color") if k in item["balloon_color"]}
        contest["problems"].append(problem)
    contest["organizations"] = [{k: p[k] for k in ("id", "name") if k in p}
                                for p in source.get("organizations", [])]
    contest["options"] = {k: source.get("options", {})[k] for k in
                          ("enable_organization", "calculation_of_penalty", "submission_timestamp_unit")
                          if k in source.get("options", {})}
    for name in ("banner", "logo"):
        if name in source:
            image = source[name]
            contest[name] = {"url": image["url"]} if isinstance(image, dict) else image
    submissions = []
    for item in snapshot["submissions"]:
        stamp = numeric(item["timestamp"])
        if not 0 <= stamp < end - start:
            raise ValueError("Submission timestamp falls outside the contest")
        submissions.append({k: item[k] for k in ("id", "team_id", "problem_id", "timestamp", "status")})
    submitted = {str(s["team_id"]) for s in submissions}
    teams = [{k: p[k] for k in ("id", "name", "group", "organization_id") if k in p}
             for p in snapshot["teams"] if str(p["id"]) in submitted]
    return {"contest": contest, "teams": teams, "submissions": submissions}


def restore_problem_colors(snapshot, reference):
    """Backfill missing presentation metadata without replacing archived results."""
    value = copy.deepcopy(snapshot)
    colors = {str(p["id"]): p["balloon_color"] for p in project(reference)["contest"]["problems"]
              if p.get("balloon_color")}
    for problem in value["contest"]["problems"]:
        if not problem.get("balloon_color") and str(problem["id"]) in colors:
            problem["balloon_color"] = copy.deepcopy(colors[str(problem["id"])])
    return value


def without_problem_colors(snapshot):
    value = copy.deepcopy(snapshot)
    for problem in value["contest"]["problems"]:
        problem.pop("balloon_color", None)
    return value


def freeze_snapshot(snapshot, cutoff):
    value = project(snapshot)
    start, end = value["contest"]["start_time"], value["contest"]["end_time"]
    if not start <= cutoff <= end:
        raise ValueError("Frozen cutoff is outside the contest")
    value["contest"]["freeze_time"] = cutoff
    for item in value["submissions"]:
        if item["timestamp"] >= cutoff - start:
            item["status"] = "PENDING"
    return value


def decode_key(encoded):
    try:
        key = base64.b64decode(encoded.strip(), validate=True)
    except Exception:
        raise ValueError("BOARD_ARCHIVE_KEY must be a base64-encoded 32-byte key") from None
    if len(key) != 32:
        raise ValueError("BOARD_ARCHIVE_KEY must be a base64-encoded 32-byte key")
    return key


def encrypt_archive(snapshot, key, metadata):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    header = {"format": FORMAT, "variant": "final", **metadata}
    aad, nonce = dumps(header), os.urandom(12)
    ciphertext = AESGCM(key).encrypt(nonce, dumps(project(snapshot)), aad)
    return {"format": FORMAT, "aad": base64.b64encode(aad).decode(),
            "nonce": base64.b64encode(nonce).decode(), "ciphertext": base64.b64encode(ciphertext).decode()}


def decrypt_archive(envelope, key, contest_id):
    from cryptography.hazmat.primitives.ciphers.aead import AESGCM
    if envelope.get("format") != FORMAT:
        raise ValueError("Unsupported encrypted archive")
    try:
        aad = base64.b64decode(envelope["aad"], validate=True)
        nonce = base64.b64decode(envelope["nonce"], validate=True)
        ciphertext = base64.b64decode(envelope["ciphertext"], validate=True)
        plaintext = AESGCM(key).decrypt(nonce, ciphertext, aad)
        metadata = json.loads(aad)
        value = json.loads(plaintext)
    except Exception:
        raise ValueError("Archive authentication failed; no final data was published") from None
    if (metadata.get("format") != FORMAT or metadata.get("variant") != "final"
            or metadata.get("contest_id") != contest_id):
        raise ValueError("Archive does not match this contest")
    return project(value), metadata
