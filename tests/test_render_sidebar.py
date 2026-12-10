import os
import re
import subprocess
import sys

import pytest
from screen import has_line, strip, width, widths_ok

from party_hud import collect, common, render

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
FIXTURE = os.path.join(ROOT, "tests", "fixtures", "sidebar.json")
SGR = r"\033\[[0-9;:]*m"


@pytest.fixture(scope="module")
def cli():
    """party.py --fixture at width 33, the drawable width of the default 34-column sidebar: (ansi, text)."""
    out = subprocess.run(
        [sys.executable, os.path.join(ROOT, "party.py"), "--fixture", FIXTURE, "--width", "33"],
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    return out, strip(out)


@pytest.fixture(scope="module")
def sel():
    """The fixture rendered with %4 (squad Server) selected: (ansi, text)."""
    out = render.render(collect.collect(FIXTURE)["towns"], 33, "%4") + "\n"
    return out, strip(out)


@pytest.fixture
def snap():
    return collect.collect(FIXTURE)


@pytest.fixture
def towns(snap):
    return snap["towns"]


@pytest.fixture
def agents(towns):
    return [a for t in towns for a in t["agents"]]


def test_every_box_line_is_33_columns_wide(cli):
    assert widths_ok(cli[1])


def test_layout_squads_then_the_cards_of_the_viewed_squad(cli):
    assert re.search("╭─ Squads 2 .*[╭╔][─═] claude [─═].*[╭╔][─═] claude [─═]", cli[1], re.DOTALL)


def test_cards_dont_list_other_squads_members(cli):
    assert "z zzz" not in cli[1]


def test_viewed_squad_has_the_gold_bar(cli):
    assert has_line("^│▌ .* Studio", cli[1])


def test_studio_summary_and_location_pin(cli):
    assert has_line("Studio \U000f034e +!1 ⠋1 +│", cli[1])


def test_server_with_only_an_asleep_member_sums_up_as_zzz_1(cli):
    assert has_line("Server +zzz 1 │", cli[1])


def test_waiting_member_sorts_before_busy(cli):
    assert re.search("審查員.*! wait.*Frontend.*⠋ busy", cli[1], re.DOTALL)


def test_text_card_has_class_icon_name_class_and_status_on_one_line(cli):
    assert has_line("Frontend (Warrior|Merchant|Thief|Cleric|Scholar|Hunter|Apothecary|Dancer) +⠋ busy ║", cli[1])


def test_selected_card_has_a_gold_double_frame_and_the_arrow(cli):
    assert re.search("38;2;226;178;74m╔═[^╝]*❯[^╝]*Frontend", cli[0], re.DOTALL)


def test_squad_with_someone_waiting_has_an_orange_name(cli):
    assert has_line("1;38;2;240;160;80mStudio", cli[0])


def test_unselected_card_has_a_dim_thin_frame_and_dimmed_name(cli):
    assert re.search("38;2;240;160;80m╭─[^╯]*38;2;138;143;168m審查員", cli[0], re.DOTALL)


def test_hp_value_area(cli):
    assert has_line("║ .HP  176k/200k ", cli[1])


def test_sp_is_on_the_line_right_after_hp(cli):
    lines = cli[1].splitlines()
    i = next(i for i, ln in enumerate(lines) if re.search("HP  *176k/200k", ln))
    assert re.search("SP  *42/60m ", lines[i + 1])


def test_hp_row_right_side_is_the_model_base_name(cli):
    assert has_line("HP +176k/200k +. Opus ║", cli[1])


def test_sp_row_right_side_is_the_number_of_subagents(cli):
    assert has_line("SP +42/60m +.1 ║", cli[1])


def test_no_subagent_detail_lines_in_the_card(cli):
    assert "executor" not in cli[1]


def test_name_from_the_session_name_and_hp_estimated_from_the_transcript(cli):
    assert re.search("審查員.*! wait.*HP +140k/200k", cli[1], re.DOTALL)


def test_hp_88_percent_is_teal(cli):
    assert has_line(r"4m.\[58;2;126;214;168m", cli[0])


def test_select_4_gives_server_the_gold_bar(sel):
    assert has_line("^│▌ .* Server", sel[1])
    assert not has_line("^│▌ .* Studio", sel[1])


def test_select_4_shows_only_servers_card(sel):
    assert sum(bool(re.search("^[╭╔][─═] claude [─═]", ln)) for ln in sel[1].splitlines()) == 1


def test_select_4_lists_no_studio_members(sel):
    assert "審查員" not in sel[1]


def test_idle_with_expired_cache_is_asleep_with_hp_from_the_transcript(sel):
    assert re.search("一個很.*z zzz.*HP +50k/200k +║.*SP +0/60m +║", sel[1], re.DOTALL)


def test_hp_25_percent_is_yellow(sel):
    assert re.search("58;2;226;178;74m.*1;38;2;226;178;74m5", sel[0], re.DOTALL)


def test_viewed_squad_gold_name_and_unviewed_waiting_squad_orange_mark(sel):
    assert re.search("38;2;240;160;80m!.*Studio.*38;2;226;178;74mServer", sel[0], re.DOTALL)


def test_select_4_every_box_line_is_33_wide(sel):
    assert widths_ok(sel[1])


def test_empty_squad_selected_every_box_line_is_33_wide(towns):
    e = [*towns, dict(towns[1], name="Empty", agents=[])]
    assert widths_ok(strip(render.render(e, 33, "%1", focus="squad", squad=2) + "\n"))


def test_sidebar_pane_is_not_a_squad_member(snap, agents):
    assert snap["panes"]["%9"]["window_panes"] == 0
    assert "%9" not in [a["pane"] for a in agents]


def test_peek_replaces_the_status_box(towns):
    peek = strip(render.render(towns, 33, "%1", ["line1", "", "最後一行", "", ""], "sidebar"))
    assert "Peek · Frontend" in peek
    assert "最後一行" in peek
    assert "140k" in strip(render.render(towns, 33, "%1", None, "sidebar"))
    assert not any(t in peek for t in ("HP", "140k", "審查員", "Thief"))


def test_sidebar_key_hints_are_in_english(towns):
    hint = strip(render.render(towns, 34, "%1", None, "sidebar")).splitlines()[-1]
    assert "? keys" in hint
    assert "q hide" in hint
    assert not re.search(r"[一-鿿]", hint)


def test_selected_squad_row_gets_the_warm_gold_background(towns):
    rows = render.render(towns, 33, "%1", focus="squad", squad=1).splitlines()
    assert any(common.bg("view") in ln and "Server" in ln for ln in rows)


@pytest.fixture
def tall(towns):
    return strip(render.render(towns, 33, "%1", [f"L{i}" for i in range(100)], "sidebar", 40)).splitlines()


def test_peek_fills_the_remaining_height(tall):
    assert len(tall) == 40
    assert any("L99" in ln for ln in tall)
    assert sum(ln.startswith("│L") for ln in tall) > 12


def test_peek_keeps_the_key_hints_on_the_last_line(tall):
    assert len(tall) == 40
    assert "q hide" in tall[-1]


def test_key_hints_are_pinned_to_the_last_line(towns):
    low = strip(render.render(towns, 33, "%1", None, "sidebar", 40)).splitlines()
    assert len(low) == 40
    assert "q hide" in low[-1]


def test_squad_without_agents_says_empty_with_one_info_card(towns):
    empty = [*towns, dict(towns[1], name="Empty", agents=[])]
    eq = strip(render.render(empty, 33, "%1", focus="squad", squad=2))
    assert re.search(r"Empty +\(empty\) │", eq)
    assert "no agents ⏎ open session" in eq
    assert "╭─ claude" not in eq


@pytest.fixture
def e3(towns):
    return [*towns, *(dict(towns[1], name=f"E{k}", agents=[]) for k in range(4)), towns[0]]


@pytest.mark.parametrize("art_on", [False, True])
def test_consecutive_empty_squads_collapse_into_one_row(e3, art_on):
    ec = strip(render.render(e3, 33, "%1", art=art_on)).splitlines()
    ecur = strip(render.render(e3, 33, "%1", focus="squad", squad=3, art=art_on)).splitlines()
    assert sum("+4 empty" in ln for ln in ec) == 1
    assert not any("E0" in ln or "(empty)" in ln for ln in ec)
    assert all(width(ln) == 33 for ln in ec if ln[:1] in "╭│╰")
    assert sum("+1 empty" in ln for ln in ecur) == 0
    assert sum("+" in ln and "empty" in ln for ln in ecur) == 1
    assert "+2 empty" in "".join(ecur)
    assert "".join(ecur).count("(empty)") == 2
    assert "E0" in "".join(ecur)


@pytest.mark.parametrize("art_on", [False, True])
def test_the_viewed_squad_is_not_folded(e3, art_on):
    ev = strip(render.render(e3[2:5] + e3[:1], 33, "%zz", art=art_on))
    assert "+2 empty" in ev
    assert "+3 empty" not in ev
    assert "E0" in ev
    assert "no agents" in ev


@pytest.mark.parametrize("art_on", [False, True])
def test_a_single_empty_squad_is_never_folded(e3, art_on):
    e1 = strip(render.render(e3[:3] + e3[-1:], 33, "%1", art=art_on)).splitlines()
    assert "E0" in "".join(e1)
    assert "(empty)" in "".join(e1)
    assert "+1 empty" not in "".join(e1)


def test_no_sp_data_drops_the_sp_row(agents):
    no_sp = [re.sub(SGR, "", ln) for ln in render.card({**agents[0], "sp": None, "fresh": False}, 33, True)]
    assert len(no_sp) == 4
    assert not any("SP" in ln for ln in no_sp)
    assert any("HP" in ln for ln in no_sp)
    assert all(width(ln) == 33 for ln in no_sp)


def test_art_card_without_sp_is_as_tall_as_the_portrait(agents):
    no_sp = [re.sub(SGR, "", ln) for ln in render.card({**agents[0], "sp": None, "fresh": False}, 33, False, True)]
    assert len(no_sp) == render.PORTRAIT_CELLS[1] + 2
    assert not any("SP" in ln for ln in no_sp)
    assert all(width(ln) == 33 for ln in no_sp)


def test_clicking_a_row_of_a_status_box_selects_that_member(towns):
    rm3 = []
    st3 = strip(render.render(towns, 33, "%1", row_map=rm3)).splitlines()
    rows = [i for i, ln in enumerate(st3) if "Thief" in ln or "140k" in ln]
    assert rows
    assert all(rm3[i] == ("agent", "%2") for i in rows)


def test_sp_is_cache_minutes_left():
    assert render.sp_points({"sp": (10.0, 300)}) == 1
    assert render.sp_points({"sp": (3600.0, 3600)}) == 60
    assert render.sp_points({"sp": None}) is None


@pytest.fixture
def art_page(towns):
    """The fixture rendered with art at width 33: (stripped rows, row map)."""
    arm = []
    return strip(render.render(towns, 33, "%1", row_map=arm, art=True)).splitlines(), arm


def test_art_every_box_line_is_33_wide(art_page):
    assert any(ln.startswith("╔") for ln in art_page[0])
    assert all(width(ln) == 33 for ln in art_page[0] if ln[:1] in "╭│╰╔║╚")


def test_art_two_rows_per_squad(art_page):
    aw = "\n".join(art_page[0])
    assert re.search("Studio +!1 ⠋1 │\n│▌\U0010eeee.{8}\U0010eeee.{2} 2 members · 1 waiting +\U000f034e │", aw)
    assert re.search(r"Server +zzz 1 │\n│ \U0010eeee.{8}\U0010eeee.{2} 1 member · 1 asleep +│", aw)


def test_squad_summary_counts_idle_members_between_done_and_asleep():
    assert (
        strip(render.squad_summary([{"status": s} for s in ("sleep", "idle", "idle", "done")], 99)[0]) == "✓1 ·2 zzz 1"
    )


def test_viewed_squad_rows_are_warm_gold_and_own_squad_gets_the_pin(towns):
    hr = render.render(towns, 33, "%4", art=True, here="Studio").splitlines()
    tinted = [strip(ln) for ln in hr if common.bg("view") in ln]
    assert len(tinted) == 2
    assert "Server" in tinted[0]
    assert "member" in tinted[1]
    assert all(t.startswith("│▌") for t in tinted)
    assert any("Studio" in strip(ln) for ln in hr)
    assert sum(render.PIN_ICON in strip(ln) for ln in hr) == 1
    assert render.PIN_ICON in strip(hr[hr.index(next(ln for ln in hr if "Studio" in strip(ln))) + 1])


def test_art_both_squad_rows_map_to_that_squad(art_page):
    arm = art_page[1]
    assert sum(1 for t in arm if t == ("squad", 0)) == 2
    assert sum(1 for t in arm if t == ("squad", 1)) == 2


def test_art_card_is_a_3_row_portrait(art_page, agents):
    aw = art_page[0]
    fr = next(i for i, ln in enumerate(aw) if "Frontend" in ln)
    icon = common.class_icon(next(a for a in agents if a["pane"] == "%1"))
    assert aw[fr].startswith("║❯")
    assert re.search(f"{icon} Frontend +⠋ busy ║", aw[fr])
    assert re.search(f"\U0010eeee.{{2}} {render.HP_ICON}HP  176k/200k +{render.MODEL_ICON} Opus ║", aw[fr + 1])
    assert re.search(f"SP +42/60m +{common.SUMMON_ICON}1 ║", aw[fr + 2])
    assert aw[fr + 3].startswith("╚")
    assert aw[fr - 1].startswith("╔═ claude")


def test_model_badge():
    assert render.model_badge({"model": "Opus 5.5"}, 7) == render.MODEL_ICON + " Opus"
    assert render.model_badge({"model": "Sonnet 5.5"}, 7) == "Sonnet"
    assert render.model_badge({}, 7) == ""


NAR = {"hp": 100, "hp_left": 1_000_000, "hp_max": 1_000_000, "model": "Opus 5.5", "sp": None}
NAR2 = dict(NAR, hp_left=890_000, hp_max=1_200_000)


def hp_row(a, cols):
    return re.sub(SGR, "", render.stat_rows(a, cols)[0])


def test_narrow_sidebar_keeps_the_hp_value_whole_and_the_badge_yields():
    n31, n30 = hp_row(NAR, 20), hp_row(NAR, 19)
    assert n31.endswith(f"HP     1M/1M {render.MODEL_ICON} Opus")
    assert n30.endswith(f"HP    1M/1M {render.MODEL_ICON} Opus")
    assert common.cw(n30) == 19
    assert hp_row(NAR2, 19).endswith("HP 890k/1.2M  Opus")


def test_narrow_sidebar_drops_the_badge_before_cutting_the_value():
    n17, n13 = hp_row(NAR2, 17), hp_row(NAR2, 11)
    assert n17.rstrip().endswith("HP 890k/1.2M")
    assert "Op" not in n17
    assert common.cw(n17) == 17
    assert n13.endswith("890k")
    assert "/" not in n13
    assert common.cw(n13) == 11


def test_ui_text_is_all_english(towns, agents):
    done = dict(agents[0], status="done", hp_left=410000, hp_max=1000000)
    text = (
        render.render(towns, 33, "%1", hints="sidebar")
        + render.render(towns, 33, "%1", art=True)
        + render.render(towns, 33, "%1", ["x"], "sidebar")
    )
    en_lv = {
        "live": True,
        "text": "",
        "start": 1000,
        "end": None,
        "tool": "Bash: ls",
        "said": "thinking",
        "prev": {"text": "## Earlier\nold report", "start": 1, "end": 2},
        "task": {"ask": "do it", "files": [], "cmds": 2, "agents": 0, "dir": "~/x", "branch": "main", "cwd": "/x"},
    }
    en_rep = {"text": "## Result\nall done", "start": 100, "end": 860}
    en_sub = {"type": "executor", "desc": "Execute ticket 001", "text": "## Result\nsub said hi"}
    en_busy = dict(done, summons=[{"type": "executor", "desc": "Branch"}, {"type": "executor", "desc": "Branch 2"}])
    one_summon = [{"type": "executor", "desc": "Branch"}]
    en_pages = [
        render.render_report(dict(done, status="working"), "Studio", en_lv, [], 60, now=1723),
        render.render_report(dict(done, status="working", summons=one_summon), "Studio", en_lv, [], 60, now=1723),
        render.render_report(en_busy, "Studio", dict(en_rep, subagents=[en_sub]), [], 60),
        render.render_report(en_busy, "Studio", en_rep, [], 60, art=True, banner=(40, 5)),
        render.render_report(
            dict(done, status="working", summons=one_summon),
            "Studio",
            en_lv,
            [],
            150,
            art=True,
            banner=(118, 15),
            portrait=(24, 14),
            now=1723,
        ),
        render.render_report(en_busy, "Studio", en_rep, [], 150, art=True, banner=(118, 15), portrait=(24, 14)),
    ]
    text += "".join(en_pages)
    names = [t["name"] for t in towns] + [a["name"] for a in agents]
    for nm in names + [s["desc"] for a in agents for s in a.get("summons", [])]:
        text = text.replace(nm, "")
    assert not re.search(r"[一-鿿＀-￯]", text)


LOW = {"hp": 8, "hp_left": 16000, "hp_max": 200000, "sp": None, "fresh": False}


def test_hp_at_10_percent_or_less_blinks_red(monkeypatch):
    red, dim = "\x1b[1;38;2;208;96;90m", "\x1b[1;38;2;138;143;168m"
    monkeypatch.setattr(render, "_tick", 0)
    on = render.stat_rows(LOW, 22)[0]
    monkeypatch.setattr(render, "_tick", 1)
    off = render.stat_rows(LOW, 22)[0]
    monkeypatch.setattr(render, "_tick", 0)
    mid = render.stat_rows(dict(LOW, hp=30, hp_left=60000), 22)[0]
    assert red in on
    assert red not in off
    assert dim in off
    assert "\x1b[1;38;2;226;178;74m" in mid
    assert red not in mid


def test_hp_and_sp_rows_are_exact_width():
    for a in (LOW, {"hp": None, "sp": None}, {"hp": 100, "sp": None, "fresh": True}):
        assert all(len(strip(r)) == 22 for r in render.stat_rows(a, 22))


def test_value_row_label_left_value_right_underline_in_bar_color():
    mr = render.meter_row("HP", "hp", "124k", "fg", "/200k", 50, "hp", 22)
    assert strip(mr) == "HP" + " " * 11 + "124k/200k"
    assert mr.count(render.ul("hp")) == 11
    assert mr.count(render.ul("line")) == 11


def test_unknown_value_underline_is_all_dim():
    assert render.meter_row("SP", "sp", "--", "fg", "", None, "dim", 22).count(render.ul("line")) == 22


def test_squad_with_unseen_done_member_says_n_done(towns):
    dt = [dict(towns[1], agents=[dict(towns[1]["agents"][0], status="done")])]
    dw = strip(render.render(dt, 33, None, art=True))
    assert render.squad_alert(dt[0]["agents"]) == "done"
    assert re.search(r"1 member · 1 done", dw)


def test_crew_done_leaves_the_squad_dark():
    lead_idle = {"pane": "%1", "status": "idle"}
    crew_done = {"pane": "%2", "status": "done", "lead": "%1"}
    solo_done = {"pane": "%3", "status": "done"}
    crew_wait = {"pane": "%4", "status": "waiting", "lead": "%1"}
    assert render.squad_alert([lead_idle, crew_done]) is None
    assert render.squad_alert([lead_idle, crew_done, crew_wait]) == "waiting"
    assert render.squad_alert([lead_idle, crew_done, solo_done]) == "done"


@pytest.fixture
def mouse(towns):
    rm = []
    return strip(render.render(towns, 33, "%1", row_map=rm)).splitlines(), rm


def test_mouse_row_map_is_no_longer_than_the_screen(mouse):
    lines, rm = mouse
    assert len(rm) <= len(lines)


def test_mouse_rows_map_to_member_or_squad(mouse):
    lines, rm = mouse
    for needle, target in (("審查員", ("agent", "%2")), ("Frontend", ("agent", "%1")), ("Server", ("squad", 1))):
        rows = [i for i, ln in enumerate(lines) if needle in ln]
        assert rows
        assert all(rm[i] == target for i in rows)


@pytest.fixture
def many_members(towns, agents):
    """40 members in one squad at 33x24 with %130 selected: (rows, row map)."""
    many = [dict(towns[0], agents=[dict(agents[0], pane=f"%{i}", summons=[]) for i in range(100, 140)])]
    rm2 = []
    return strip(render.render(many, 33, "%130", None, "sidebar", 24, rm2)).splitlines(), rm2


def test_too_many_members_fit_the_height_and_keep_the_selected_one(many_members):
    short, rm2 = many_members
    assert len(short) <= 24
    assert len(rm2) <= len(short)
    assert ("agent", "%130") in rm2


def test_cards_that_dont_fit_show_more_above_and_below(many_members):
    short, rm2 = many_members
    up = next((ln for ln in short if "▲" in ln), "")
    down = next((ln for ln in short if "▼" in ln), "")
    shown = len({p for p in rm2 if p and p[0] == "agent"})
    assert re.fullmatch(r" *▲ \d+ more *", up)
    assert re.fullmatch(r" *▼ \d+ more *", down)
    assert int(up.split()[1]) + int(down.split()[1]) + shown == 40


def test_everything_fits_no_more_hints(mouse):
    assert not any("more" in ln for ln in mouse[0])


@pytest.fixture
def crowd(towns, agents):
    """12 squads of 2 members, %200 + 2k and %201 + 2k in squad k."""
    return [
        dict(
            towns[0],
            name=f"Sq{k}",
            agents=[dict(agents[0], pane=f"%{200 + 2 * k + j}", summons=[], focus=False) for j in range(2)],
        )
        for k in range(12)
    ]


@pytest.mark.parametrize("use_art", [True, False])
@pytest.mark.parametrize(("k", "pane"), [(0, "%200"), (11, "%222")])
def test_12_squads_at_33x24_keep_the_selected_card_and_the_hint_row(crowd, use_art, k, pane):
    cm = []
    cl = strip(render.render(crowd, 33, pane, None, "sidebar", 24, cm, art=use_art)).splitlines()
    assert len(cl) == 24
    assert cl[-1].lstrip().startswith("⏎")
    assert sum(ln.startswith("╔") for ln in cl) == 1
    assert any(ln.startswith("║❯") for ln in cl)
    assert any(ln.startswith("╚") for ln in cl)
    assert ("agent", pane) in cm
    assert ("squad", k) in cm


def squads_page(crowd, pane):
    cm = []
    cl = strip(render.render(crowd, 33, pane, None, "sidebar", 24, cm, art=True)).splitlines()
    return cl, cm


def test_squads_dont_fit_last_squad_viewed_shows_more_above(crowd):
    cl, cm = squads_page(crowd, "%222")
    box_end = next(i for i, ln in enumerate(cl) if ln.startswith("╰"))
    shown = {p[1] for p in cm if p and p[0] == "squad"}
    assert re.fullmatch(r"│ *▲ \d+ more *│", cl[1])
    assert int(cl[1].strip("│ ").split()[1]) == 12 - len(shown)
    assert 11 in shown
    assert 0 not in shown
    assert not any("▼" in ln for ln in cl[:box_end])


def test_squads_dont_fit_the_more_row_maps_to_none(crowd):
    box_end = next(i for i, ln in enumerate(squads_page(crowd, "%222")[0]) if ln.startswith("╰"))
    cl, cm = squads_page(crowd, "%200")
    assert cm[0] is None
    assert cm[1] == ("squad", 0)
    assert cm[box_end - 1] is None
    assert cm[box_end] is None
    assert "▼" in cl[box_end - 1]
    assert all(cm[i] == ("squad", (i - 1) // 2) for i in range(1, box_end - 1))
    assert int(cl[box_end - 1].strip("│ ").split()[1]) == 12 - len({p[1] for p in cm if p and p[0] == "squad"})


def test_squads_all_fit_no_more_rows(crowd):
    cl, cm = squads_page(crowd[:3], "%200")
    assert not any("more" in ln for ln in cl)
    assert cl[0].startswith("╭─ Squads 3")
    assert cl[7].startswith("╰")
    assert cm[:8] == [None, *[("squad", k // 2) for k in range(6)], None]


def test_squad_focus_gold_bar_and_no_selected_card(towns):
    sq = strip(render.render(towns, 33, "%1", focus="squad", squad=1)).splitlines()
    assert any(ln.startswith("│▌") and "Server" in ln for ln in sq)
    assert not any(ln.startswith("╔") for ln in sq)


def test_squad_list_taller_than_the_pane_cuts_the_row_map(towns):
    many = [dict(towns[0], name=f"s{i}") for i in range(12)]
    rm = []
    tall = render.render(many, 33, "%1", height=24, hints="sidebar", row_map=rm, art=True)
    assert len(tall.split("\n")) == 24
    assert len(rm) == 23


def test_member_at_the_usage_limit_says_limit_in_a_33_column_card(agents):
    a = dict(next(a for a in agents if a["status"] == "waiting"), reason="limited", name="a long name " * 4)
    for art in (False, True):
        rows = [strip(ln) for ln in render.card(a, 33, False, art)]
        assert any("! limit" in ln for ln in rows)
        assert all(width(ln) == 33 for ln in rows)


@pytest.mark.parametrize("role", ["總監", "a-role-longer-than-eight", "監"])
@pytest.mark.parametrize("name", ["lead", "a long name " * 4, "你好世界你好世界你好"])
def test_role_shows_before_the_name_in_every_33_and_26_column_card(agents, role, name):
    for a in (dict(agents[0], role=role, name=name), dict(agents[0], role=role, name=name, lead="%9")):
        for cols, art_card in ((33, False), (33, True), (26, False), (26, True)):
            rows = [strip(ln) for ln in render.card(a, cols, False, art_card)]
            assert all(width(ln) == cols for ln in rows)
            assert common.clip(role, render.ROLE_MAX)[:2] in rows[1]
    assert common.fg("amber", True) in "".join(render.card(a, 33, False))


def test_role_and_name_fit_the_room_and_drop_the_role_when_there_is_no_room():
    a = {"name": "名字很長的成員", "role": "總監"}
    assert render.role_and_name(a, 1) == ("", "")
    assert render.role_and_name({**a, "role": ""}, 9) == ("", "名字很…")
    assert render.role_and_name(a, 2)[0] == ""
    for room in range(3, 20):
        role, name = render.role_and_name(a, room)
        assert role and common.cw(role) + 1 + common.cw(name) <= room


NARROW = 26


def with_role(snap, pane, role="總監"):
    return [
        dict(t, agents=[dict(a, role=role) if a["pane"] == pane else a for a in t["agents"]]) for t in snap["towns"]
    ]


@pytest.mark.parametrize("art_on", [False, True], ids=["text", "art"])
def test_narrow_sidebar_lines_are_exactly_the_width(towns, art_on):
    rows = strip(render.render(towns, NARROW, "%1", hints="sidebar", height=30, art=art_on)).splitlines()
    assert any(ln.startswith("╔") for ln in rows)
    assert all(width(ln) == NARROW for ln in rows if ln.strip())


def test_narrow_sidebar_hint_row_has_no_trailing_space_past_the_width():
    row = strip(render.hint_line("sidebar", NARROW))
    assert row.endswith("q hide")
    assert width(row) == NARROW


@pytest.mark.parametrize("art_on", [False, True], ids=["text", "art"])
def test_narrow_card_keeps_5_rows_name_then_hp_then_sp(agents, art_on):
    rows = [strip(ln) for ln in render.card(agents[1], NARROW, False, art_on)]
    assert len(rows) == 5
    assert all(width(ln) == NARROW for ln in rows)
    assert "Frontend" in rows[1] and "busy" in rows[1]
    assert "HP" in rows[2] and "176k" in rows[2] and "Opus" in rows[2]
    assert "SP" in rows[3] and "42" in rows[3]


def test_narrow_art_card_has_8_cell_meters_without_the_max(agents):
    rows = [strip(ln) for ln in render.card(agents[1], NARROW, False, True)]
    assert f"{render.HP_ICON}HP 176k   {render.MODEL_ICON} Opus │" in rows[2]
    assert "/" not in rows[2] + rows[3]
    assert f"{render.SP_ICON}SP  42m" in rows[3]


def test_narrow_text_card_keeps_the_max_and_moves_the_class_name_to_the_title(agents):
    rows = [strip(ln) for ln in render.card(agents[1], NARROW, False)]
    assert "claude" in rows[0] and "Warrior" in rows[0]
    assert "Warrior" not in rows[1]
    assert "176k/200k" in rows[2] and "/60m" in rows[3]


def test_cards_of_33_columns_and_up_keep_the_full_layout(agents):
    assert "Warrior" in strip(render.card(agents[1], 33, False)[1])
    assert "Warrior" not in strip(render.card(agents[1], 32, False)[1])
    assert render.image_row(render.portrait_id(agents[1]), 0, 6) in render.card(agents[1], 33, False, True)[1]
    assert "\U0010eeee" not in render.card(agents[1], 32, False, True)[1]


@pytest.mark.parametrize("model", ["Opus 5.5", "Sonnet 5.5", "Haiku 5.5"])
@pytest.mark.parametrize("top", [200_000, 1_000_000, 1_200_000])
@pytest.mark.parametrize("art_on", [False, True], ids=["text", "art"])
def test_narrow_cards_keep_the_model_for_leads_and_crew(agents, model, top, art_on):
    word = model.split()[0]
    for cols in range(NARROW, 33):
        for a in (agents[1], dict(agents[1], lead="%9")):
            a = dict(a, model=model, hp_left=top - 1000, hp_max=top)
            rows = [strip(ln) for ln in render.card(a, cols, False, art_on)]
            assert all(width(ln) == cols for ln in rows)
            assert word in rows[2]


def test_narrow_art_card_says_a_change_while_the_model_gives_way(agents):
    row = strip(render.card(dict(agents[1], hp_delta=40), NARROW, False, True)[2])
    assert "+40%" in row and "Opus" not in row
    assert width(row) == NARROW


def test_narrow_art_card_truncates_the_name_and_keeps_the_hp_value():
    long_a = dict(NAR2, name="party-hud-long-name", cls=0, kind="claude", status="working", sp=(600.0, 3600))
    nc = [re.sub(SGR, "", ln) for ln in render.card(long_a, NARROW, True, True)]
    assert all(width(ln) == NARROW for ln in nc)
    assert "890k" in nc[2]
    assert "…" in nc[1]
    assert "party-hud-long-name" not in nc[1]


def test_narrow_card_keeps_role_and_name(agents):
    row = strip(render.card(dict(agents[1], role="總監", name="kb-32"), NARROW, False, True)[1])
    assert "總監 kb-32" in row


def test_narrow_card_without_sp_keeps_the_portrait_rows(agents):
    rows = render.card({**agents[1], "sp": None, "fresh": False}, NARROW, False, True)
    assert len(rows) == 5
    assert "SP" not in strip(rows[3])
    assert render.image_row(render.small_portrait_id(agents[1]), 1, 4) in rows[3]


def test_narrow_art_card_uses_the_small_portrait_beside_hp_and_sp(agents):
    rows = render.card(agents[1], NARROW, False, True)
    cols = render.SMALL_PORTRAIT_CELLS[0]
    assert "\U0010eeee" not in rows[1]
    assert render.image_row(render.small_portrait_id(agents[1]), 0, cols) in rows[2]
    assert render.image_row(render.small_portrait_id(agents[1]), 1, cols) in rows[3]
    assert render.image_row(render.portrait_id(agents[1]), 0, render.PORTRAIT_CELLS[0]) not in "".join(rows)


def test_portraits_to_send_follow_the_card_size(agents):
    assert render.sidebar_portraits(agents, 33) == {render.portrait_id(a) for a in agents}
    assert render.sidebar_portraits(agents, 32) == {render.small_portrait_id(a) for a in agents}


def test_art_shows_at_every_sidebar_width(towns):
    for cols in (NARROW, 30, 33):
        assert "\U0010eeee" in render.render(towns, cols, "%1", art=True)


def test_a_role_pane_is_pinned_on_the_top_row_of_a_narrow_sidebar_even_from_another_squad(snap):
    towns = with_role(snap, "%4")
    rm = []
    rows = strip(render.render(towns, NARROW, "%1", row_map=rm)).splitlines()
    assert "總監" in rows[0] and "一個" in rows[0] and "zzz" in rows[0]
    assert width(rows[0]) == NARROW
    assert rm[0] == ("pin", "%4")
    assert rows[1].startswith("╭─ Squads")


def test_a_role_pane_is_pinned_even_in_its_own_squad(snap):
    rows = strip(render.render(with_role(snap, "%1"), NARROW, "%1")).splitlines()
    assert "總監" in rows[0]


def test_no_pinned_row_from_33_columns_or_without_a_role(snap, towns):
    assert strip(render.render(with_role(snap, "%4"), 33, "%1")).splitlines()[0].startswith("╭─ Squads")
    assert strip(render.render(towns, NARROW, "%1")).splitlines()[0].startswith("╭─ Squads")


def test_the_pinned_row_of_the_selected_pane_is_highlighted(snap):
    towns = with_role(snap, "%4")
    picked = render.render(towns, NARROW, "%4").splitlines()[0]
    other = render.render(towns, NARROW, "%1").splitlines()[0]
    assert strip(picked) == strip(other)
    assert picked == render.highlight(other)


def test_squad_summary_leaves_out_the_least_urgent_counts_that_do_not_fit():
    five = [{"status": s} for s in ("waiting", "working", "done", "idle", "sleep")]
    assert strip(render.squad_summary(five, 99)[0]) == "!1 ⠋1 ✓1 ·1 zzz 1"
    assert strip(render.squad_summary(five, 8)[0]) == "!1 ⠋1 ✓1"
    assert strip(render.squad_summary(five, 7)[0]) == "!1 ⠋1"
    assert render.squad_summary(five, 7)[1] == 5
    assert render.squad_summary(five, 1)[1] == 0


def five_statuses(towns, name):
    five = [
        dict(towns[0]["agents"][0], pane=f"%{50 + k}", status=s)
        for k, s in enumerate(("waiting", "working", "done", "idle", "sleep"))
    ]
    return [dict(towns[0], name=name, agents=five)]


@pytest.mark.parametrize("art_on", [False, True], ids=["text", "art"])
def test_narrow_squad_row_keeps_the_name_and_the_most_urgent_count(towns, art_on):
    rows = strip(render.render(five_statuses(towns, "projects"), NARROW, "%50", art=art_on)).splitlines()
    head = next(ln for ln in rows if "!1" in ln)
    assert "projects" in head
    assert "zzz" not in head
    assert width(head) == NARROW


def test_wide_squad_row_cuts_the_name_before_the_counts(towns):
    rows = strip(render.render(five_statuses(towns, "a-very-long-squad-name"), 33, "%50")).splitlines()
    head = next(ln for ln in rows if "!1" in ln)
    assert "zzz 1" in head and "…" in head


def waiting_far(towns, n=8):
    members = [dict(towns[0]["agents"][1], pane=f"%{60 + k}", status="working", focus=False) for k in range(n)]
    members[-1] = dict(members[-1], status="waiting", name="needs-you")
    return [dict(towns[0], agents=members)]


@pytest.mark.parametrize("art_on", [False, True], ids=["text", "art"])
def test_narrow_sidebar_keeps_a_waiting_card_on_screen(towns, art_on):
    rm = []
    rows = strip(render.render(waiting_far(towns), NARROW, "%60", None, "sidebar", 24, rm, art=art_on)).splitlines()
    assert any("needs-you" in ln for ln in rows)
    assert any(ln.startswith("╔") for ln in rows)
    assert ("agent", "%67") in rm and ("agent", "%60") in rm
    assert any("more" in ln for ln in rows)


def test_many_waiting_cards_leave_the_selected_card_whole(towns):
    members = [dict(m, status="waiting") for m in waiting_far(towns)[0]["agents"]]
    rows = strip(render.render([dict(towns[0], agents=members)], NARROW, "%67", None, "sidebar", 24)).splitlines()
    assert len(rows) == 24
    assert any(ln.startswith("╚") for ln in rows)


def test_waiting_card_next_to_the_selected_one_still_lets_the_rest_fill_the_room(towns):
    first, second, waiting = waiting_far(towns, 3)[0]["agents"]
    members = [first, waiting, {**second, "sp": None, "fresh": False}]
    rows = strip(render.render([dict(towns[0], agents=members)], NARROW, "%60", None, "sidebar", 18)).splitlines()
    assert sum(ln.startswith(("╭", "╔")) for ln in rows) == 4
    assert not any("more" in ln for ln in rows)


def test_narrow_sidebar_keeps_one_row_for_a_single_more_row(towns):
    rows = strip(render.render(waiting_far(towns), NARROW, "%60", None, "sidebar", 20)).splitlines()
    assert sum(ln.startswith(("╭─ claude", "╔═ claude")) for ln in rows) == 3
    assert sum("more" in ln for ln in rows) == 1


def test_wide_sidebar_keeps_two_rows_for_more_rows(towns):
    rows = strip(render.render(waiting_far(towns), 33, "%60", None, "sidebar", 20)).splitlines()
    assert sum(ln.startswith(("╭─ claude", "╔═ claude")) for ln in rows) == 2


def test_selected_last_card_shows_only_the_more_row_above(towns):
    rows = strip(render.render(waiting_far(towns), NARROW, "%67", None, "sidebar", 24)).splitlines()
    assert any("▲" in ln for ln in rows)
    assert not any("▼" in ln for ln in rows)


def test_sidebar_narrower_than_the_minimum_draws_at_the_minimum(towns):
    rows = strip(render.render(towns, 10, "%1")).splitlines()
    assert all(width(ln) == render.MIN_WIDTH == NARROW for ln in rows if ln.strip())


def test_wide_sidebar_scrolls_around_the_selected_card_only(towns):
    rows = strip(render.render(waiting_far(towns), 33, "%60", None, "sidebar", 24)).splitlines()
    assert not any("needs-you" in ln for ln in rows)


def test_pinned_rows_leave_the_selected_card_whole_on_a_short_screen(crowd):
    pinned = [dict(t, agents=[dict(a, role="總監") for a in t["agents"]]) if k == 1 else t for k, t in enumerate(crowd)]
    rows = strip(render.render(pinned, NARROW, "%200", None, "sidebar", 18)).splitlines()
    assert len(rows) == 18
    assert any(ln.startswith("╔") for ln in rows)
    assert any(ln.startswith("╚") for ln in rows)


def test_sidebar_key_help_fits_a_narrow_sidebar():
    rows = render.help_screen("sidebar", NARROW, 30)
    assert all(width(strip(ln)) == NARROW for ln in rows)


def test_narrow_card_says_limit_at_the_usage_limit(agents):
    a = dict(agents[0], reason="limited", name="a long name " * 4)
    for art_on in (False, True):
        rows = [strip(ln) for ln in render.card(a, NARROW, False, art_on)]
        assert "! limit" in rows[1]
        assert all(width(ln) == NARROW for ln in rows)


def test_report_key_help_overlay_fits_a_narrow_pane():
    rows = render.help_overlay([" " * NARROW] * 30, "report", NARROW, 30)
    assert all(width(strip(ln)) == NARROW for ln in rows)
