"""Adapt the pinned XCPCIO 0.104.1 display to our DOMjudge scoreboard."""

import re


def apply_submission_time(output):
    # SubmissionsTable is shared with the standings drilldowns. Only its
    # top-level submissions tab opts into a whole-second display.
    path = output / "assets/Board-CK5r23hm.js"
    code = path.read_text(encoding="utf-8")
    props = "__name:`SubmissionsTable`,props:{rank:null,submissions:null,"
    setup = "removeBorder:{type:Boolean},enableFilter:null},setup(e){"
    tab = 'submissions:h(F).getSubmissions(),"enable-filter":'
    edits = [
        (props, props + "wholeSeconds:{type:Boolean},"),
        (setup, setup + """
            function submitTime(row, detail) {
                if (e.wholeSeconds) return formatElapsedTime(Math.floor(row.timestampToSecond));
                return detail ? row.timestampDisplayFormatWithMilliSecond : row.timestampDisplayFormatWithSecond;
            }
        """),
        (tab, 'wholeSeconds:true,' + tab),
        ("I(e.timestampDisplayFormatWithSecond)", "I(submitTime(e,false))"),
        ("I(e.timestampDisplayFormatWithMilliSecond)", "I(submitTime(e,true))"),
    ]
    for before, after in edits:
        if code.count(before) != 1:
            raise ValueError(f"Unexpected submissions table in XCPCIO: {before}")
        code = code.replace(before, after)
    # The pinned package exports getTimeDiff(seconds) as T.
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
    names = {p.name: p.stem + ".domjudge3.js" for p in assets}
    references = re.compile("|".join(re.escape(name) for name in names))
    for path in [*assets, *output.glob("*.html"), *output.glob("*.js")]:
        text = path.read_text(encoding="utf-8")
        path.write_text(references.sub(lambda match: names[match.group()], text), encoding="utf-8")
    for path in assets:
        path.rename(path.with_name(names[path.name]))
