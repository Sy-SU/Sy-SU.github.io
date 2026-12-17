"""Adapt the pinned XCPCIO 0.104.1 display to our DOMjudge scoreboard."""

import re
from pathlib import Path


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


def apply_resolver_link(output):
    # Leave the export panel in place. A native link loads the standalone page
    # without carrying the XCPCIO component, filters or snapshot query along.
    patch_module(output, "Board-CK5r23hm.js", [
        ("__name:`Utility`,props:{rank:null},setup(e){let t=e,{t:n}=P(),r=o(),i=l(),a=Ne(),s=C().dataSource;"
         "function c(){s?a.value=`resolver`:i.push(`/resolver/?data-source=${r.path}`)}"
         "function u(){s?a.value=`balloon`:i.push(`/balloon/?data-source=${r.path}`)}"
         "function d(){s?a.value=`countdown`:i.push(`/countdown/?data-source=${r.path}`)}",
         "__name:`Utility`,props:{rank:null},setup(e){let t=e,{t:n}=P();"),
        ("j(`button`,{btn:``,title:`Countdown`,onClick:d},I(h(n)(`type_menu.countdown`)),1),"
         "j(`button`,{btn:``,title:`Balloon`,onClick:u},I(h(n)(`type_menu.balloon`)),1),"
         "j(`button`,{btn:``,title:`Resolver`,onClick:c},I(h(n)(`type_menu.resolver`)),1)",
         'j("a",{btn:``,title:`Resolver`,href:window.BOARD_ARCHIVE.base+"resolver/"},I(h(n)(`type_menu.resolver`)),1)'),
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


def apply_official_first_solves(output):
    # XCPCIO iterates submissions chronologically up to the current replay time.
    # Claim a problem before group filtering so changing tabs cannot reassign it.
    patch_module(output, "rank-CemlLGHo.js", [
        ("buildRank(){", "buildRank(){const firstOfficial = new Set();"),
        ("if(a===void 0||this.filterTeamByOrg(a)||o===void 0)return;", """
            if (!a || !o) return;
            const team = a, run = n;
            run.isFirstSolved = !team.isUnofficial && !run.isIgnore && run.isAccepted()
                && !firstOfficial.has(run.problemId);
            if (run.isFirstSolved) firstOfficial.add(run.problemId);
            if (this.filterTeamByOrg(team)) return;
        """),
        ("(o.statistics.firstSolveSubmissions.length===0||o.statistics.firstSolveSubmissions"
         "[o.statistics.firstSolveSubmissions.length-1].timestamp===n.timestamp)"
         "&&(n.isFirstSolved=!0,e.isFirstSolved=!0,o.statistics.firstSolveSubmissions.push(n))",
         "n.isFirstSolved&&(e.isFirstSolved=!0,o.statistics.firstSolveSubmissions.push(n))"),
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
    # The submissions tab and the standings dialogs share this table. Only
    # format the time cell and its tooltip, leaving ranking and replay intact.
    path = output / "assets/Board-CK5r23hm.js"
    code = path.read_text(encoding="utf-8")
    display = "I(formatElapsedTime(Math.floor(e.timestampToSecond)))"
    edits = [
        ("I(e.timestampDisplayFormatWithSecond)", display),
        ("I(e.timestampDisplayFormatWithMilliSecond)", display),
    ]
    for before, after in edits:
        if code.count(before) != 1:
            raise ValueError(f"Unexpected submissions table in XCPCIO: {before}")
        code = code.replace(before, after)
    # The pinned package exports getTimeDiff(seconds) as T.
    code = 'import {T as formatElapsedTime} from "./TheInput-B_3nExdb.js";\n' + code
    path.write_text(code, encoding="utf-8")


def apply_final_table(output):
    # Leave the replayable builds unchanged. In the final-only build use
    # XCPCIO's own scoring, grouping, standings rows and summary components.
    rank = "rank-CemlLGHo.js"
    patch_module(output, rank, [
        ("let t=new b;t.id=e.id??e.team_id", "let t=new b;t.standing=e.standing;t.id=e.id??e.team_id"),
        ("isEqualRank(e){return this.solvedProblemNum",
         "isEqualRank(e){if(this.standing)return this.standing.place===e.standing.place;return this.solvedProblemNum"),
        ("this.teams.forEach(e=>e.calcSolvedData(this.contest.options)),this.teams.sort(b.compare),"
         "this.buildTeamRank(),this.buildOrgRank()", "applyFinalTable(this),this.buildOrgRank()"),
    ])
    path = output / "assets" / rank
    helper = Path(__file__).resolve().parents[1] / "web/final-table.js"
    path.write_text(helper.read_text() + "\n" + path.read_text())
    patch_module(output, "Board-CK5r23hm.js", [
        (',{title:`type_menu.submissions`,keyword:`submissions`},{title:`type_menu.statistics`,keyword:`statistics`},'
         '{title:`type_menu.utility`,keyword:`utility`}', ''),
        (',{title:`type_menu.options`,keyword:`options`,isModal:!0}', ''),
        ('"need-scroll":!0,rank:h(F)', '"need-scroll":!1,rank:h(F)'),
        ("isCompactLayout:{type:Boolean},readonly:{type:Boolean},enableOrgModal:",
         "isCompactLayout:{type:Boolean},readonly:{type:Boolean,default:true},enableOrgModal:"),
        ("return e.firstSolveSubmissions.length===0?`Null`:`${e.firstSolveSubmissions[0].timestampToMinute}`",
         'return e.firstMinute??"—"'),
        ("return e.lastSolveSubmissions.length===0?`Null`:`${e.lastSolveSubmissions[0].timestampToMinute}`",
         'return e.lastMinute??"—"'),
        *[(props + 'function r(){n.value=!1}', props + 'function r(){}') for props in (
            '__name:`TeamProblemBlock`,props:{rank:null,team:null,p:null},setup(e){let t=e,n=z(!0);',
            '__name:`ProblemBlock`,props:{rank:null,problem:null},setup(e){let t=e,n=z(!0);',
        )],
    ])


def apply_contest_state(output, *, standings_only=False, official_first_solves_only=False, standalone_resolver=False):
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
    if standalone_resolver:
        apply_resolver_link(output)
    apply_school_medals(output)
    apply_statistics_tabs(output)
    if official_first_solves_only:
        apply_official_first_solves(output)
    if standings_only:
        apply_final_table(output)

    # All module imports, including Vite's lazy preload map, must resolve to
    # the same release even when an edge still has the upstream bundles cached.
    assets = sorted((output / "assets").glob("*.js"))
    suffix = ".final2.js" if standings_only else ".archive6.js"
    if official_first_solves_only:
        suffix = ".official1.js"
    if standalone_resolver:
        suffix = ".resolver1.js"
    names = {p.name: p.stem + suffix for p in assets}
    references = re.compile("|".join(re.escape(name) for name in names))
    for path in [*assets, *output.glob("*.html"), *output.glob("*.js")]:
        text = path.read_text(encoding="utf-8")
        path.write_text(references.sub(lambda match: names[match.group()], text), encoding="utf-8")
    for path in assets:
        path.rename(path.with_name(names[path.name]))
