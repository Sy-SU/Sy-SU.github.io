"""Adapt the pinned XCPCIO 0.104.1 display to our DOMjudge scoreboard."""

import re


def apply_submission_time(output):
    # These are presentation call sites in the pinned distributable. Keep its
    # numeric timestamps intact for sorting, replay, and ICPC penalty rules.
    seconds = "timestampDisplayFormatWithSecond"
    last_attempt = "Math.floor(e.lastSubmitTimestamp/60)"
    last_time = "formatElapsedTime(Math.floor(e.lastSubmitTimestamp))"
    patches = {
        "rank-CemlLGHo.js": [
            ("get timestampDisplayFormatWithSecond(){let e=this.timestampToSecond,",
             "get timestampDisplayFormatWithSecond(){let e=Math.floor(this.timestampToSecond),", 1),
        ],
        "Board-CK5r23hm.js": [
            (last_attempt, last_time, 2),  # standings and exported standings image
            ("width:56,align:`middle`", "width:96,align:`middle`", 1),
            ("firstSolveSubmissions[0].timestampToMinute", "firstSolveSubmissions[0]." + seconds, 1),
            ("lastSolveSubmissions[0].timestampToMinute", "lastSolveSubmissions[0]." + seconds, 1),
            ("I(e.solvedTimestampToMinute)+`' `", "I(formatElapsedTime(Math.floor(e.solvedTimestamp)))", 1),
            ("e.timestampDisplayFormatWithMilliSecond", "e." + seconds, 1),
            ("SUBMIT_TIMESTAMP)return e.timestampToMinute", "SUBMIT_TIMESTAMP)return e." + seconds, 1),
            ('"w-12":``,flex:``,"justify-center":``,"font-sans"',
             'class:`submission-clock`,flex:``,"justify-center":``,"font-sans"', 1),
        ],
        "ProblemStatistics-Bq2ujlYT.js": [("g(e.timestampToMinute)", "e." + seconds, 1)],
        "Balloon-CmN4sCYj.js": [("submission.timestampToMinute", "submission." + seconds, 1)],
        "Resolver--9dss2ij.js": [(last_attempt, last_time, 2)],
    }
    for filename, edits in patches.items():
        path = output / "assets" / filename
        code = path.read_text(encoding="utf-8")
        for before, after, expected in edits:
            if code.count(before) != expected:
                raise ValueError(f"Unexpected XCPCIO time display in {filename}: {before}")
            code = code.replace(before, after)
        if "formatElapsedTime(" in code:
            # TheInput exports XCPCIO's getTimeDiff(seconds) as T.
            code = 'import {T as formatElapsedTime} from "./TheInput-B_3nExdb.js";\n' + code
        path.write_text(code, encoding="utf-8")


def apply_contest_state(output):
    module = output / "assets/TheInput-B_3nExdb.js"
    source = module.read_text(encoding="utf-8")
    original = "t.isSameOrAfter(this.getEndTime())?gi.FINISHED:"
    # The feed sets freeze_time to end_time on thaw. A positive freeze duration
    # therefore remains active after the clock stops, including in old snapshots.
    updated = "t.isSameOrAfter(this.getEndTime())&&this.freezeDurationTimestamp===0?gi.FINISHED:"
    if source.count(original) != 1:
        raise ValueError("Unexpected XCPCIO contest state implementation")
    module.write_text(source.replace(original, updated), encoding="utf-8")

    apply_submission_time(output)

    # All module imports, including Vite's lazy preload map, must resolve to
    # the same release even when an edge still has the upstream bundles cached.
    assets = sorted((output / "assets").glob("*.js"))
    names = {p.name: p.stem + ".domjudge2.js" for p in assets}
    references = re.compile("|".join(re.escape(name) for name in names))
    for path in [*assets, *output.glob("*.html"), *output.glob("*.js")]:
        text = path.read_text(encoding="utf-8")
        path.write_text(references.sub(lambda match: names[match.group()], text), encoding="utf-8")
    for path in assets:
        path.rename(path.with_name(names[path.name]))
