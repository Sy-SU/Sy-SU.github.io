"""Adapt the pinned XCPCIO 0.104.1 display to our DOMjudge scoreboard."""

import re


def patch_module(output, name, edits):
    path = output / "assets" / name
    code = path.read_text(encoding="utf-8")
    for before, after in edits:
        if code.count(before) != 1:
            raise ValueError(f"Unexpected XCPCIO module {name}: {before}")
        code = code.replace(before, after)
    path.write_text(code, encoding="utf-8")


def apply_static_navigation(output):
    # Year directories use Vue routing. Each contest has a separate runtime
    # and base URL, so its card and links back home need native anchors.
    patch_module(output, "_...all_-uB4qvc31.js", [
        ("x(_,{to:t.data.boardLink,", 'x("a",{href:window.BASE_URL+t.data.boardLink.split("/").pop()+"/",'),
    ])
    home = 'href:window.BOARD_ARCHIVE?.home||window.BASE_URL'
    patch_module(output, "NavBar-C1IRldj6.js", [
        ('l(d,{"icon-btn":``,title:c(n)(`button.home`),to:`/`',
         'l("a",{"icon-btn":``,title:c(n)(`button.home`),' + home),
        ('l(n,{to:`/`,"mr-4"', 'l("a",{' + home + ',"mr-4"'),
        ('l(n,{to:`/`,"hover:underline"', 'l("a",{' + home + ',"hover:underline"'),
        ('l(n,{flex:', 'l("a",{flex:'),
        ('"dark:text-white":``,to:`/`', '"dark:text-white":``,' + home),
    ])


def apply_school_medals(output):
    # XCPCIO normally uses the displayed rank for medals. Keep the overall
    # standing, but count only eligible solvers for the HZAU contest quotas.
    # For a group view reuse the full field's awards at the same replay time.
    patch_module(output, "rank-CemlLGHo.js", [
        ("calcAwards(e){if(e)for(let t of e)this.rank>=t.minRank&&this.rank<=t.maxRank",
         "calcAwards(e,place=this.rank){if(e)for(let t of e)place>=t.minRank&&place<=t.maxRank"),
        ("buildRank(){return", """buildRank(){
          const quotas = this.contest.medal?.all &&
              this.contest.awards?.get("all")?.filter(award => award.medalType !== "Honorable");
          let overall;
          if (quotas && this.options.enableFilterTeamsByGroup) {
              overall = new this.constructor(this.contest, this.originTeams, this.getSubmissions());
              overall.buildRank();
          }
          let place = 0;
          return"""),
        ("this.teams.forEach(e=>e.calcAwards(this.contest.awards?.get(this.options.group)))",
         """this.teams.forEach(team => {
             if (!quotas) team.calcAwards(this.contest.awards?.get(this.options.group));
             else if (overall) team.awards = overall.teamsMap.get(team.id).awards.slice();
             else if (!team.isUnofficial && team.isEffectiveTeam) team.calcAwards(quotas, ++place);
         })"""),
    ])


def apply_statistics_tabs(output):
    # None of the public snapshots carry a submission language. XCPCIO uses
    # the same list for rendering tabs and resolving old ?tab=languages URLs.
    patch_module(output, "TheInput-B_3nExdb.js", [
        ("[`overview`,`problems`,`submissions`,`languages`,`teams`]",
         "[`overview`,`problems`,`submissions`,`teams`]"),
    ])
    # Per-problem dialogs use the default chart list, outside the tab menu.
    patch_module(output, "SubmissionCharts-ADnW443I.js", [
        ("[`verdict`,`language`,`language-verdict`,`time`]", "[`verdict`,`time`]"),
    ])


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
    apply_static_navigation(output)
    apply_school_medals(output)
    apply_statistics_tabs(output)

    # All module imports, including Vite's lazy preload map, must resolve to
    # the same release even when an edge still has the upstream bundles cached.
    assets = sorted((output / "assets").glob("*.js"))
    names = {p.name: p.stem + ".archive5.js" for p in assets}
    references = re.compile("|".join(re.escape(name) for name in names))
    for path in [*assets, *output.glob("*.html"), *output.glob("*.js")]:
        text = path.read_text(encoding="utf-8")
        path.write_text(references.sub(lambda match: names[match.group()], text), encoding="utf-8")
    for path in assets:
        path.rename(path.with_name(names[path.name]))
