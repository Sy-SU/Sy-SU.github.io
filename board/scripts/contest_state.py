"""Adapt XCPCIO 0.104.1's clock to the freeze boundary in our DOMjudge feed."""

import re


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

    # All module imports, including Vite's lazy preload map, must resolve to
    # the same release even when an edge still has the upstream bundles cached.
    assets = sorted((output / "assets").glob("*.js"))
    names = {p.name: p.stem + ".domjudge1.js" for p in assets}
    references = re.compile("|".join(re.escape(name) for name in names))
    for path in [*assets, *output.glob("*.html"), *output.glob("*.js")]:
        text = path.read_text(encoding="utf-8")
        path.write_text(references.sub(lambda match: names[match.group()], text), encoding="utf-8")
    for path in assets:
        path.rename(path.with_name(names[path.name]))
