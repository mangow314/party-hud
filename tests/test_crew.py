"""Crew sub-commands: --summon, --dismiss, the crew round files, and crew grouping under leads."""

import json
import os
import shlex
import subprocess
import sys
import time

import pytest
from screen import strip

import party
from party_hud import codex_log, collect, processes, render, sidebars

FS = collect.FIELD_SEP
READY = f"claude{FS}123\n"
OPENS = ("split-window", "new-window", "new-session")


class FakeTmux:
    """tmux for summon: the caller is %1, a new pane is %9; shows are the screens the new pane reports in turn."""

    def __init__(self):
        self.calls = []
        self.shows = [READY]
        self.has_crew = False
        self.crew_lead = ""
        self.lead_alive = True
        self.pane_alive = True
        self.listed = True

    def run(self, args, timeout=None):
        self.calls.append(tuple(args))
        if args[0] == "display-message" and args[-1] == FS.join(["#{pane_id}", "#{@party_lead}"]):
            return 0, args[3] + FS + self.crew_lead + "\n", ""
        # tmux exits 0 for a pane that does not exist and prints no pane id
        if args[0] == "display-message" and args[-1] == "#{pane_id}":
            return 0, (args[3] if self.lead_alive else "") + "\n", ""
        if args[0] in OPENS:
            return 0, "%9\n", ""
        if args[0] == "has-session":
            return (0 if self.has_crew else 1), "", ""
        if args[0] == "display-message" and args[-1] == FS.join(["#{window_width}", "#{window_height}"]):
            return 0, f"132{FS}41\n", ""
        if args[0] == "display-message":
            show = self.shows.pop(0) if len(self.shows) > 1 else self.shows[0]
            return 0, (args[3] + FS if self.pane_alive else "") + show, ""
        return 0, "", ""

    def opened(self):
        return next(c for c in self.calls if c[0] in OPENS)

    def blocked(self):
        return any(c[0] in (*OPENS, "set-option") for c in self.calls)


@pytest.fixture
def tm(monkeypatch):
    fake = FakeTmux()
    monkeypatch.setattr(sidebars, "tmux_run", fake.run)
    monkeypatch.setattr(collect, "tmux_run", fake.run)
    monkeypatch.setattr(
        sidebars, "tmux", lambda *a: fake.calls.append(a) or ("screen" if a[0] == "capture-pane" else "")
    )
    monkeypatch.setattr(sidebars.time, "sleep", lambda s: None)
    monkeypatch.setattr(processes, "proc_children", lambda pid: [])
    monkeypatch.setattr(
        sidebars, "get_snapshot", lambda: {"towns": [{"agents": [{"pane": "%9"}] if fake.listed else []}]}
    )
    monkeypatch.setenv("TMUX_PANE", "%1")
    return fake


@pytest.fixture
def clock(monkeypatch):
    """time.monotonic that moves only when summon sleeps."""
    t = [0.0]
    monkeypatch.setattr(time, "monotonic", lambda: t[0])
    monkeypatch.setattr(sidebars.time, "sleep", lambda s: t.__setitem__(0, t[0] + s))
    return t


def test_summon_ready_prints_the_pane_id(tm, tmp_path):
    assert sidebars.summon("claude", str(tmp_path), False, 5) == (0, "%9\n", "")


def test_summon_default_creates_the_crew_session_at_the_callers_window_size(tm, tmp_path):
    sidebars.summon("claude", str(tmp_path), False, 5)
    new = ("new-session", "-d", "-s", "crew-1", "-x", "132", "-y", "41", "-P", "-F", "#{pane_id}", "-c")
    assert (*new, str(tmp_path), "claude") in tm.calls


def test_summon_sets_party_lead_on_the_new_pane(tm, tmp_path):
    sidebars.summon("claude", str(tmp_path), False, 5)
    assert ("set-option", "-p", "-t", "%9", "@party_lead", "%1") in tm.calls


def test_summon_default_with_the_crew_session_there_opens_a_window_in_it(tm, tmp_path):
    tm.has_crew = True
    sidebars.summon("claude", str(tmp_path), False, 5)
    assert ("new-window", "-d", "-t", "crew-1:", "-P", "-F", "#{pane_id}", "-c", str(tmp_path), "claude") in tm.calls
    assert not any(c[0] == "new-session" for c in tm.calls)


def test_summon_here_splits_the_callers_window(tm, tmp_path):
    sidebars.summon("claude", str(tmp_path), False, 5, here=True)
    assert tm.opened() == ("split-window", "-t", "%1", "-P", "-F", "#{pane_id}", "-c", str(tmp_path), "claude")


def test_summon_window_and_here_together_is_rc_2_without_tmux(tm, tmp_path):
    assert sidebars.summon("claude", str(tmp_path), True, 5, here=True)[0] == 2
    assert not tm.calls


def test_summon_window_opens_a_new_window_and_codex_skips_its_update_prompt(tm, tmp_path):
    sidebars.summon("codex", str(tmp_path), True, 5)
    cmd = "codex -c check_for_update_on_startup=false"
    assert tm.opened() == ("new-window", "-P", "-F", "#{pane_id}", "-c", str(tmp_path), cmd)


def test_summon_doubles_every_hash_in_cwd(tm, tmp_path):
    hashed = tmp_path / "a#(b)#{c}"
    hashed.mkdir()
    sidebars.summon("codex", str(hashed), True, 5)
    opened = tm.opened()
    assert opened[opened.index("-c") + 1] == str(tmp_path / "a##(b)##{c}")


def test_summon_read_only_codex_runs_with_a_read_only_sandbox(tm, tmp_path):
    sidebars.summon("codex", str(tmp_path), False, 5, True, True)
    cmd = "codex -c check_for_update_on_startup=false -s read-only"
    assert tm.opened() == ("split-window", "-t", "%1", "-P", "-F", "#{pane_id}", "-c", str(tmp_path), cmd)


def test_summon_read_only_default_crew_session_gets_the_read_only_command(tm, tmp_path):
    sidebars.summon("claude", str(tmp_path), False, 5, True)
    assert any(c[0] == "new-session" and c[-1] == collect.READ_ONLY_CMDS["claude"] for c in tm.calls)


def test_summon_read_only_claude_denies_edit_tools_without_plan_mode(tm, tmp_path):
    rc, _, _ = sidebars.summon("claude", str(tmp_path), False, 5, True, True)
    assert rc == 0
    cmd = tm.opened()[-1]
    assert "plan" not in cmd
    assert "--permission-mode" not in cmd
    assert cmd.startswith("claude --disallowedTools Edit,Write,NotebookEdit,")


@pytest.mark.parametrize(
    "tool",
    [
        "mcp__claude_ai_Gmail__send_message",
        "mcp__claude_ai_Gmail__reply",
        "mcp__claude_ai_Gmail__forward",
        "mcp__plugin_discord_discord__reply",
        "mcp__plugin_telegram_telegram__reply",
        "mcp__claude-artifacts__publish_version",
        "mcp__claude-artifacts__publish_files",
        "mcp__claude-artifacts__edit_version",
        "mcp__claude_ai_Claude_Docs__create",
        "mcp__claude_ai_Claude_Docs__update",
        "CronCreate",
        "RemoteTrigger",
        "PushNotification",
        "SendUserFile",
    ],
)
def test_summon_read_only_claude_denies_tools_that_send_or_publish(tm, tmp_path, tool):
    sidebars.summon("claude", str(tmp_path), False, 5, True, True)
    denied = shlex.split(tm.opened()[-1])
    assert denied[:2] == ["claude", "--disallowedTools"]
    assert len(denied) == 3
    assert tool in denied[2].split(",")


@pytest.mark.parametrize(
    ("kind", "cmd"),
    [("agy", "agy --mode plan"), ("grok", "grok --permission-mode plan")],
)
def test_summon_read_only_starts_each_agent_in_its_plan_mode(tm, tmp_path, kind, cmd):
    rc, _, _ = sidebars.summon(kind, str(tmp_path), False, 5, True, True)
    assert rc == 0
    assert tm.opened()[-1] == cmd


@pytest.mark.parametrize(
    ("kind", "cmd"),
    [
        ("claude", "claude --model m-1"),
        ("codex", "codex -c check_for_update_on_startup=false -m m-1"),
        ("agy", "agy --model m-1"),
        ("grok", "grok -m m-1"),
    ],
)
def test_summon_model_goes_to_each_agents_own_model_option(tm, tmp_path, kind, cmd):
    rc, _, _ = sidebars.summon(kind, str(tmp_path), False, 5, model="m-1")
    assert rc == 0
    assert tm.opened()[-1] == cmd


def test_summon_model_reaches_the_agent_as_one_shell_quoted_argument(tm, tmp_path):
    hostile = "a b'c\"; touch x #$(id)"
    sidebars.summon("claude", str(tmp_path), False, 5, model=hostile)
    assert shlex.split(tm.opened()[-1]) == ["claude", "--model", hostile]


@pytest.mark.parametrize(
    ("kw", "opened"),
    [
        ({"read_only": True}, ("new-session", "codex -c check_for_update_on_startup=false -s read-only -m m-1")),
        ({"window": True}, ("new-window", "codex -c check_for_update_on_startup=false -m m-1")),
        ({"here": True}, ("split-window", "codex -c check_for_update_on_startup=false -m m-1")),
    ],
    ids=["read-only", "window", "here"],
)
def test_summon_model_works_with_read_only_window_and_here(tm, tmp_path, kw, opened):
    sub = tmp_path / "sub"
    sub.mkdir()
    rc, _, _ = sidebars.summon(
        "codex", str(sub), kw.get("window", False), 5, kw.get("read_only", False), kw.get("here", False), "m-1"
    )
    call = tm.opened()
    assert rc == 0
    assert (call[0], call[-1]) == opened
    assert call[call.index("-c") + 1] == str(sub)


def test_summon_model_is_set_on_the_new_pane(tm, tmp_path):
    sidebars.summon("claude", str(tmp_path), False, 5, model="m-1")
    assert ("set-option", "-p", "-t", "%9", "@party_model", "m-1") in tm.calls


def test_summon_without_model_sets_no_model_on_the_pane(tm, tmp_path):
    sidebars.summon("claude", str(tmp_path), False, 5)
    assert tm.opened()[-1] == "claude"
    assert not any("@party_model" in c for c in tm.calls)


@pytest.mark.parametrize(
    "kw", [{}, {"window": True}, {"here": True}, {"read_only": True}], ids=["default", "window", "here", "read-only"]
)
def test_summon_by_crew_whose_lead_pane_exists_is_rc_6_and_opens_nothing(tm, tmp_path, kw):
    tm.crew_lead = "%0"
    rc, out, err = sidebars.summon(
        "claude", str(tmp_path), kw.get("window", False), 5, kw.get("read_only", False), kw.get("here", False)
    )
    assert rc == 6
    assert out == ""
    assert "report to your lead" in err
    assert not tm.blocked()


def test_summon_by_crew_whose_lead_pane_is_gone_summons_as_usual(tm, tmp_path):
    tm.crew_lead, tm.lead_alive = "%0", False
    rc, _, _ = sidebars.summon("claude", str(tmp_path), False, 5)
    assert rc == 0
    assert any(c[0] == "new-session" for c in tm.calls)


def test_summon_of_an_unknown_agent_is_rc_2_without_tmux(tm, tmp_path):
    assert sidebars.summon("vim", str(tmp_path), False, 5)[0] == 2
    assert not tm.calls


def test_summon_outside_tmux_is_rc_2(tm, tmp_path, monkeypatch):
    monkeypatch.delenv("TMUX_PANE")
    assert sidebars.summon("claude", str(tmp_path), False, 5)[0] == 2
    assert not tm.calls


def test_summon_timeout_is_rc_3_with_the_pane_id_on_stderr(tm, tmp_path, clock):
    tm.shows = [f"bash{FS}1\n"]
    rc, out, err = sidebars.summon("claude", str(tmp_path), False, 3)
    assert rc == 3
    assert out == ""
    assert "%9" in err


def test_summon_is_not_ready_until_the_snapshot_lists_the_pane(tm, tmp_path, clock):
    tm.listed = False
    rc, _, err = sidebars.summon("claude", str(tmp_path), False, 3)
    assert rc == 3
    assert "%9" in err


def test_summon_of_a_pane_that_closes_before_it_is_ready_is_rc_2_at_once(tm, tmp_path, clock):
    tm.shows, tm.pane_alive = [f"{FS}\n"], False
    assert sidebars.summon("claude", str(tmp_path), False, 3) == (2, "", "no such pane: %9\n")
    assert clock[0] == 0.0


def agent(pane, kind="claude", window="@1"):
    return {"pane": pane, "kind": kind, "window": window, "status": "idle"}


def mk_towns(*ts):
    return {n: {"name": n, "agents": list(ag)} for n, ag in ts}


def test_crew_members_join_the_leads_squad_under_the_lead():
    towns = mk_towns(("main", [agent("%1"), agent("%7")]), ("crew-1", [agent("%2", "codex"), agent("%3", "grok")]))
    collect.adopt_crews(towns, {"%1": ("", False, "@1"), "%2": ("%1", False, "@2"), "%3": ("%1", False, "@2")})
    assert list(towns) == ["main"]
    got = collect.group_under_leads(towns["main"]["agents"], {"%2": ("%1", False, "@2"), "%3": ("%1", False, "@2")})
    assert [x["pane"] for x in got] == ["%1", "%2", "%3", "%7"]


def test_crew_squad_whose_lead_is_gone_stays_as_it_is():
    towns = mk_towns(("main", [agent("%7")]), ("crew-1", [agent("%2", "codex")]))
    collect.adopt_crews(towns, {"%2": ("%1", False, "@2")})
    assert list(towns) == ["main", "crew-1"]
    assert [x["pane"] for x in towns["crew-1"]["agents"]] == ["%2"]


def test_crew_inside_a_crew_keeps_every_agent_in_one_squad_whatever_the_order():
    nest = {"%5": ("%0", False, "@5"), "%6": ("%5", False, "@6")}
    seen = []
    for order in (("crew-0", "crew-5", "main"), ("crew-5", "crew-0", "main")):
        pool = {"main": [agent("%0")], "crew-0": [agent("%5")], "crew-5": [agent("%6")]}
        towns = mk_towns(*((n, pool[n]) for n in order))
        collect.adopt_crews(towns, nest)
        seen.append({n: sorted(x["pane"] for x in t["agents"]) for n, t in towns.items()})
    assert seen[0] == seen[1] == {"crew-0": ["%6"], "main": ["%0", "%5"]}


def test_party_lead_lists_the_member_under_its_lead():
    a, b, c = agent("%1"), agent("%2", "codex"), agent("%3", "claude", "@2")
    got = collect.group_under_leads(
        [a, c, b], {"%1": ("", False, "@1"), "%2": ("%1", False, "@1"), "%3": ("", False, "@2")}
    )
    assert [x["pane"] for x in got] == ["%1", "%2", "%3"]
    assert b.get("lead") == "%1"
    assert "lead" not in c


def test_xv_member_gets_the_only_claude_of_the_window_as_lead():
    a, x = agent("%1"), agent("%4", "codex")
    got = collect.group_under_leads([x, a], {"%1": ("", False, "@1"), "%4": ("", True, "@1")})
    assert [m["pane"] for m in got] == ["%1", "%4"]
    assert x.get("lead") == "%1"


def test_xv_member_with_two_claudes_in_the_window_is_an_ordinary_member():
    a, a2, x = agent("%1"), agent("%2"), agent("%4", "codex")
    got = collect.group_under_leads(
        [a, a2, x], {"%1": ("", False, "@1"), "%2": ("", False, "@1"), "%4": ("", True, "@1")}
    )
    assert [m["pane"] for m in got] == ["%1", "%2", "%4"]
    assert "lead" not in x


def test_group_under_leads_without_lead_or_xv_keeps_the_order():
    a, b, c = agent("%1"), agent("%2", "codex"), agent("%3", "claude", "@2")
    got = collect.group_under_leads(
        [c, b, a], {"%1": ("", False, "@1"), "%2": ("", False, "@1"), "%3": ("", False, "@2")}
    )
    assert [m["pane"] for m in got] == ["%3", "%2", "%1"]
    assert not any("lead" in m for m in got)


BOSS = {
    **agent("%1"),
    "name": "boss",
    "hp": 50,
    "hp_max": 100,
    "hp_left": 50,
    "sp": None,
    "fresh": False,
    "model": "",
    "summons": [],
    "cls": 0,
    "focus": False,
    "id": "i1",
}


@pytest.mark.parametrize("art", [False, True])
@pytest.mark.parametrize("lead", ["", "%1"])
def test_card_lines_are_exactly_40_columns_with_and_without_a_lead(art, lead):
    rows = render.card({**BOSS, "lead": lead}, 40, False, art)
    assert {render.cw(strip(r)) for r in rows} == {40}


def test_crew_done_card_still_says_done():
    crew_done = {**BOSS, "pane": "%2", "status": "done", "lead": "%1"}
    assert "✓ done" in strip("\n".join(render.card(crew_done, 40, False, False)))


class FakeDismiss:
    """The caller is %1; the member %9 is a known agent whose @party_lead is lead."""

    def __init__(self):
        self.calls = []
        self.lead = "%1"
        self.exists = True
        self.member = {"pane": "%9", "kind": "codex", "status": "idle", "summons": [], "round": 3}

    def run(self, args, timeout=None):
        self.calls.append(tuple(args))
        # tmux exits 0 for a pane that does not exist and prints no pane id
        if args[0] == "display-message":
            return 0, (args[3] if self.exists else "") + FS + self.lead + "\n", ""
        return 0, "", ""

    def dismiss(self, pane="%9", **kw):
        self.calls.clear()
        self.member.update({"status": "idle", "summons": [], **kw})
        return sidebars.dismiss(pane)

    def killed(self):
        return any(c[0] == "kill-pane" for c in self.calls)


@pytest.fixture
def dm(monkeypatch, tmp_path):
    fake = FakeDismiss()
    monkeypatch.setattr(collect, "PARTY_DIR", str(tmp_path))
    monkeypatch.setattr(sidebars, "tmux_run", fake.run)
    monkeypatch.setattr(collect, "tmux_run", fake.run)
    monkeypatch.setattr(sidebars, "get_snapshot", lambda: {"towns": [{"agents": [fake.member]}]})
    monkeypatch.setenv("TMUX_PANE", "%1")
    return fake


def write_seen(seen):
    with open(os.path.join(collect.PARTY_DIR, "seen.json"), "w") as f:
        json.dump(seen, f)


def test_dismiss_of_an_idle_member_you_summoned_kills_the_pane(dm):
    rc, _, _ = dm.dismiss()
    assert rc == 0
    assert ("kill-pane", "-t", "%9") in dm.calls


@pytest.mark.parametrize(
    ("lead", "kw", "msg"),
    [
        ("%2", {}, "not summoned by you"),
        ("", {}, "not summoned by you"),
        ("%1", {"status": "waiting"}, "not dismissed"),
        ("%2", {"status": "waiting"}, "not summoned by you"),
        ("%1", {"status": "waiting", "summons": [{"type": "executor"}]}, "still working"),
        ("%1", {"status": "working"}, "still working"),
        ("%1", {"summons": [{"type": "executor"}]}, "still working"),
        ("%1", {"status": "done"}, "report not read yet; run --report-text first"),
    ],
    ids=[
        "lead-is-another-pane",
        "no-lead",
        "waiting",
        "waiting-and-another-lead",
        "waiting-with-subagents",
        "working",
        "running-subagents",
        "done-report-not-read",
    ],
)
def test_dismiss_refuses_with_rc_6_and_no_kill_pane(dm, lead, kw, msg):
    dm.lead = lead
    rc, _, err = dm.dismiss(**kw)
    assert rc == 6
    assert msg in err
    assert not dm.killed()


def test_dismiss_of_a_done_member_whose_seen_round_is_older_is_rc_6(dm):
    write_seen({"%9": 2})
    rc, _, err = dm.dismiss(status="done")
    assert rc == 6
    assert "report not read yet" in err
    assert not dm.killed()


def test_dismiss_of_a_done_member_whose_round_was_read_kills_the_pane_once(dm):
    write_seen({"%9": 3})
    rc, _, _ = dm.dismiss(status="done")
    assert rc == 0
    assert dm.calls.count(("kill-pane", "-t", "%9")) == 1


def test_dismiss_of_a_workmux_member_done_in_round_2_with_its_report_unread_is_rc_6(dm):
    write_seen({"%9": 1})
    dm.member = {"pane": "%9", "kind": "claude", "status": "done", "focus": False, "summons": []}
    collect.mark_unseen([{"agents": [dm.member]}], {"%9": {"status": "working", "round": 1}}, collect.read_seen())
    rc, _, err = sidebars.dismiss("%9")
    assert rc == 6
    assert "report not read yet" in err
    assert not dm.killed()


@pytest.fixture
def interrupted(dm, tmp_path, monkeypatch, capsys):
    """%9 is a codex member whose only turn was interrupted before any answer; returns a runner of --report-text %9."""
    path = tmp_path / "rollout.jsonl"
    path.write_text(
        "".join(
            json.dumps({"type": "event_msg", "payload": {"type": e, "turn_id": "t1"}}) + "\n"
            for e in ("task_started", "turn_aborted")
        )
    )
    monkeypatch.setattr(sidebars, "PARTY_DIR", str(tmp_path))
    monkeypatch.setattr(collect, "get_snapshot", lambda: {"towns": [{"agents": [dm.member]}]})
    monkeypatch.setattr(collect, "report_for", lambda a: codex_log.codex_report(str(path)))
    monkeypatch.setattr(sys, "argv", ["party.py", "--report-text", "%9"])
    dm.member["status"] = "done"

    def report_text():
        code = None
        try:
            party.main()
        except SystemExit as e:
            code = e.code
        return code, capsys.readouterr()

    return report_text


def test_dismiss_after_report_text_of_a_member_interrupted_before_any_report_kills_the_pane(dm, interrupted):
    assert dm.dismiss(status="done")[0] == 6
    code, got = interrupted()
    assert (code, got.out, got.err) == (0, "", "no report for %9\n")
    rc, _, _ = dm.dismiss(status="done")
    assert rc == 0
    assert dm.killed()


@pytest.mark.parametrize("status", ["working", "waiting"])
def test_dismiss_after_report_text_still_refuses_a_working_or_waiting_member(dm, interrupted, status):
    interrupted()
    rc, _, _ = dm.dismiss(status=status)
    assert rc == 6
    assert not dm.killed()


def test_dismiss_of_a_pane_that_is_not_an_agent_is_rc_4(dm):
    rc, _, _ = dm.dismiss("%8")
    assert rc == 4
    assert not dm.killed()


def test_dismiss_of_a_pane_that_does_not_exist_is_rc_2(dm):
    dm.exists = False
    rc, _, err = dm.dismiss()
    assert (rc, err) == (2, "no such pane: %9\n")
    assert not dm.killed()


def test_dismiss_of_a_bad_pane_id_is_rc_2_without_tmux(dm):
    rc, _, _ = dm.dismiss("9")
    assert rc == 2
    assert not dm.calls


def test_dismiss_outside_tmux_is_rc_2_without_tmux(dm, monkeypatch):
    monkeypatch.delenv("TMUX_PANE")
    rc, _, _ = dm.dismiss()
    assert rc == 2
    assert not dm.calls


@pytest.fixture
def crew(monkeypatch, tmp_path):
    """The crew root under a fresh XDG_STATE_HOME; %5 is a codex member in /work/dir at round 4."""
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setattr(sidebars, "PARTY_DIR", str(tmp_path / "run"))
    monkeypatch.setattr(collect, "PARTY_DIR", str(tmp_path / "run"))
    monkeypatch.setattr(
        party,
        "get_snapshot",
        lambda: {"towns": [{"agents": [{"pane": "%5", "kind": "codex", "status": "idle", "round": 4}]}]},
    )
    shown = (0, FS.join(["%5", "/work/dir", "1700000000", ""]) + "\n", "")
    monkeypatch.setattr(party, "tmux_run", lambda args, timeout=None: shown)
    monkeypatch.setattr(collect, "tmux_run", lambda args, timeout=None: shown)
    monkeypatch.setattr(party.subprocess, "run", lambda cmd, **kw: subprocess.CompletedProcess(cmd, 0, "", ""))
    return tmp_path / "state" / "party-hud" / "crew"


def read(root, *p):
    return (root.joinpath(*p)).read_text(encoding="utf-8")


def meta(root, *p):
    return json.loads(read(root, *p, "meta.json"))


def test_first_ask_on_a_pane_not_summoned_creates_a_session_dir(crew):
    rc, _, _ = party.ask("%5", "first?")
    sess = os.listdir(crew)
    assert rc == 0
    assert len(sess) == 1
    assert sess[0].endswith("Z-5")


def test_ask_writes_the_question_and_meta_of_round_001(crew):
    party.ask("%5", "first?")
    (sess,) = os.listdir(crew)
    m = meta(crew, sess, "round-001")
    assert read(crew, sess, "round-001", "question.md") == "first?"
    assert (m["pane"], m["agent"], m["cwd"]) == ("%5", "codex", "/work/dir")
    assert "asked_at" in m


def test_ask_stores_the_members_lead_in_meta(crew, monkeypatch):
    agent = {"pane": "%5", "kind": "codex", "status": "idle", "round": 4, "lead": "%2"}
    monkeypatch.setattr(party, "get_snapshot", lambda: {"towns": [{"agents": [agent]}]})
    party.ask("%5", "first?")
    (sess,) = os.listdir(crew)
    assert meta(crew, sess, "round-001")["lead"] == "%2"


def test_ask_stores_the_tmux_server_start_in_meta(crew):
    party.ask("%5", "first?")
    (sess,) = os.listdir(crew)
    assert meta(crew, sess, "round-001")["server_start"] == "1700000000"


def test_ask_stores_the_model_the_member_was_summoned_with_in_meta(crew, monkeypatch):
    vals = {
        "#{pane_id}": "%5",
        "#{pane_current_path}": "/work/dir",
        "#{start_time}": "1700000000",
        "#{@party_lead}": "",
        "#{@party_model}": "m-1",
    }
    monkeypatch.setattr(
        collect, "tmux_run", lambda args, timeout=None: (0, FS.join(vals[f] for f in args[-1].split(FS)) + "\n", "")
    )
    party.ask("%5", "first?")
    (sess,) = os.listdir(crew)
    assert meta(crew, sess, "round-001")["model"] == "m-1"


def test_ask_of_a_member_summoned_without_model_stores_no_model_in_meta(crew):
    party.ask("%5", "first?")
    (sess,) = os.listdir(crew)
    assert "model" not in meta(crew, sess, "round-001")


def test_report_text_save_succeeds(crew):
    party.ask("%5", "first?")
    assert sidebars.crew_replied("%5", "answer\n", 0) == ""


def test_report_text_writes_the_reply_into_the_latest_round(crew):
    party.ask("%5", "first?")
    sidebars.crew_replied("%5", "answer\n", 0)
    (sess,) = os.listdir(crew)
    m = meta(crew, sess, "round-001")
    assert read(crew, sess, "round-001", "reply.md") == "answer\n"
    assert (m["rc"], m["agent"]) == (0, "codex")
    assert "replied_at" in m


def test_report_text_rc_7_is_saved_to_the_reply_and_meta(crew):
    party.ask("%5", "first?")
    sidebars.crew_replied("%5", "answer\n", 0)
    assert sidebars.crew_replied("%5", "screen\n", 7) == ""
    (sess,) = os.listdir(crew)
    assert meta(crew, sess, "round-001")["rc"] == 7
    assert read(crew, sess, "round-001", "reply.md") == "screen\n"


@pytest.fixture
def run_main(crew, monkeypatch, capsys):
    """party.py --report-text %5 with report_text and crew_replied faked: ((exit code, stdout, stderr), what crew_replied got)."""

    def run(result, save_err, rnd=None):
        saved = []
        monkeypatch.setattr(
            party, "report_text", lambda *a: result if rnd is None else a[-1].update(round=rnd) or result
        )
        monkeypatch.setattr(party, "crew_replied", lambda pane, out, rc: saved.append((pane, out, rc)) or save_err)
        monkeypatch.setattr(sys, "argv", ["party.py", "--report-text", "%5"])
        code = None
        try:
            party.main()
        except SystemExit as e:
            code = e.code
        got = capsys.readouterr()
        return (code, got.out, got.err), saved

    return run


def seen_path():
    return os.path.join(sidebars.PARTY_DIR, "seen.json")


def test_report_text_rc_7_prints_the_screen_and_saves_it_with_rc_7(run_main):
    got, saved = run_main((7, "screen\n", "%5 is waiting for input\n"), "")
    assert got == (7, "screen\n", "%5 is waiting for input\n")
    assert saved == [("%5", "screen\n", 7)]


def test_report_text_rc_7_with_a_failed_save_stays_7_and_reports_the_error(run_main):
    got, _ = run_main((7, "screen\n", "%5 is waiting for input\n"), "save failed\n")
    assert got == (7, "screen\n", "%5 is waiting for input\nsave failed\n")


def test_report_text_rc_8_prints_the_limit_message_saves_it_with_rc_8_and_records_no_round(run_main):
    got, saved = run_main((8, "limit reached\n", "%5 hit a usage limit\n"), "", 3)
    assert got == (8, "limit reached\n", "%5 hit a usage limit\n")
    assert saved == [("%5", "limit reached\n", 8)]
    assert not os.path.exists(seen_path())


def test_report_text_rc_0_with_a_failed_save_is_rc_5(run_main):
    got, _ = run_main((0, "answer\n", ""), "save failed\n")
    assert got == (5, "answer\n", "save failed\n")


def test_report_text_rc_3_and_rc_7_record_no_round(run_main):
    run_main((3, "", "timed out waiting for %5\n"), "", 3)
    run_main((7, "screen\n", "%5 is waiting for input\n"), "", 3)
    assert not os.path.exists(seen_path())


def test_report_text_rc_0_with_no_report_records_the_round(run_main):
    run_main((0, "", "no report for %5\n"), "", 3)
    with open(seen_path()) as f:
        assert json.load(f) == {"%5": 3}


def test_report_text_of_a_report_without_a_round_records_nothing(run_main):
    run_main((0, "answer\n", ""), "")
    assert not os.path.exists(seen_path())


def test_report_text_records_the_round_of_the_report_it_read_not_the_snapshots(run_main):
    run_main((0, "answer\n", ""), "", 3)
    with open(seen_path()) as f:
        assert json.load(f) == {"%5": 3}


def test_report_text_rc_5_from_a_failed_crew_save_still_records_the_round(run_main):
    got, _ = run_main((0, "answer\n", ""), "save failed\n", 3)
    assert got == (5, "answer\n", "save failed\n")
    with open(seen_path()) as f:
        assert json.load(f) == {"%5": 3}


class Broken:
    def write(self, s):
        raise OSError("broken pipe")

    def flush(self):
        pass


def test_report_text_whose_stdout_write_fails_records_no_round(crew, monkeypatch):
    monkeypatch.setattr(party, "report_text", lambda *a: a[-1].update(round=3) or (0, "answer\n", ""))
    monkeypatch.setattr(party, "crew_replied", lambda pane, out, rc: "")
    monkeypatch.setattr(sys, "argv", ["party.py", "--report-text", "%5"])
    monkeypatch.setattr(sys, "stdout", Broken())
    with pytest.raises(OSError, match="broken pipe"):
        party.main()
    assert not os.path.exists(seen_path())


def test_second_ask_makes_round_002_in_the_same_session(crew):
    party.ask("%5", "first?")
    sess = os.listdir(crew)
    party.ask("%5", "second?")
    assert read(crew, sess[0], "round-002", "question.md") == "second?"
    assert os.listdir(crew) == sess


def test_reply_with_no_round_yet_makes_a_round_holding_only_the_reply(crew):
    sidebars.crew_replied("%7", "lone\n", 0)
    (lone,) = [d for d in os.listdir(crew) if d.endswith("Z-7")]
    assert read(crew, lone, "round-001", "reply.md") == "lone\n"
    assert not (crew / lone / "round-001" / "question.md").exists()


@pytest.fixture
def summoned(crew):
    """%5 asked twice in a session from 2026-11-01, a 15-day-old session of %9 and a newer one of %8, then --summon %5."""
    party.ask("%5", "first?")
    party.ask("%5", "second?")
    (first,) = os.listdir(crew)
    os.rename(crew / first, crew / "20261101T000000Z-5")
    old, new = crew / "20200101T000000Z-9", crew / "20261101T000000Z-8"
    old.mkdir()
    new.mkdir()
    past = time.time() - 15 * 86400
    os.utime(old, (past, past))
    return sidebars.crew_summoned("%5"), old, new


def test_summon_deletes_session_dirs_older_than_14_days_and_keeps_newer_ones(crew, summoned):
    err, old, new = summoned
    assert err == ""
    assert not old.exists()
    assert new.is_dir()
    assert (crew / "20261101T000000Z-5").is_dir()


def test_summon_always_makes_a_new_session_dir_even_when_the_pane_has_one(crew, summoned):
    assert len([d for d in os.listdir(crew) if d.endswith("Z-5") and d != "20261101T000000Z-5"]) == 1


def test_ask_after_summon_writes_round_001_of_the_new_session(crew, summoned):
    party.ask("%5", "after summon")
    (fresh,) = [d for d in os.listdir(crew) if d.endswith("Z-5") and d != "20261101T000000Z-5"]
    assert read(crew, fresh, "round-001", "question.md") == "after summon"
    assert not (crew / "20261101T000000Z-5" / "round-003").exists()


def test_ask_whose_save_fails_is_rc_5_and_still_prints_the_send_time(crew, monkeypatch, tmp_path):
    blocked = tmp_path / "blocked"
    blocked.touch()
    monkeypatch.setenv("XDG_STATE_HOME", str(blocked))
    rc, out, err = party.ask("%5", "third?")
    assert rc == 5
    assert out
    assert "could not save" in err


SERVER = "1700000000"


def saved(
    root,
    session,
    n,
    *,
    lead="%1",
    asked="20261101T000000Z",
    replied=None,
    cwd="/work",
    question="fix it\n",
    server: str | None = SERVER,
):
    path = root / session / f"round-{n:03d}"
    path.mkdir(parents=True)
    (path / "question.md").write_text(question, encoding="utf-8")
    m: dict[str, object] = {"asked_at": asked, "pane": "%5", "agent": "codex", "cwd": cwd, "lead": lead}
    if server is not None:
        m["server_start"] = server
    if replied:
        m.update(replied_at=replied, rc=0)
        (path / "reply.md").write_text("answer\n", encoding="utf-8")
    (path / "meta.json").write_text(json.dumps(m), encoding="utf-8")
    return path


def test_history_is_the_newest_5_rounds_of_that_lead_newest_first(crew):
    for n in range(1, 7):
        saved(crew, "20261101T000000Z-5", n, asked=f"20261101T00000{n}Z", question=f"q{n}\n")
    saved(crew, "20261101T000000Z-6", 1, lead="%2", asked="20261101T000009Z")
    saved(crew, "20261101T000000Z-7", 1, lead="", asked="20261101T000009Z")
    rounds, _ = sidebars.crew_history("%1", [], SERVER)
    assert [r["task"] for r in rounds] == ["q6", "q5", "q4", "q3", "q2"]


def test_history_names_a_round_by_its_worktree_else_by_the_questions_first_line(crew):
    saved(crew, "s-5", 1, cwd="/r/.git/harness/wt/fix-login/sub", asked="20261101T000002Z")
    saved(crew, "s-5", 2, question="\n  review the diff  \nmore\n", asked="20261101T000001Z")
    rounds, _ = sidebars.crew_history("%1", [], SERVER)
    assert [r["task"] for r in rounds] == ["fix-login", "review the diff"]


def test_history_gives_the_times_and_rc_of_a_round(crew):
    saved(crew, "s-5", 1, asked="20261101T000000Z", replied="20261101T000130Z")
    saved(crew, "s-5", 2, asked="20261101T000200Z")
    new, old = sidebars.crew_history("%1", [], SERVER)[0]
    assert (old["replied_at"] - old["asked_at"], old["rc"], old["agent"]) == (90, 0, "codex")
    assert (new["replied_at"], new["rc"], new["dir"]) == (None, None, str(crew / "s-5" / "round-002"))


def test_history_skips_rounds_with_missing_or_broken_files(crew):
    saved(crew, "s-5", 1, question="good\n")
    (saved(crew, "s-5", 2) / "meta.json").write_text("{not json", encoding="utf-8")
    (saved(crew, "s-5", 3) / "question.md").unlink()
    (saved(crew, "s-5", 4) / "meta.json").write_text('{"lead": "%1", "asked_at": "yesterday"}', encoding="utf-8")
    (saved(crew, "s-5", 5) / "meta.json").write_text("[]", encoding="utf-8")
    assert [r["task"] for r in sidebars.crew_history("%1", [], SERVER)[0]] == ["good"]


def test_worktrees_left_are_existing_ones_no_live_pane_is_in(crew, tmp_path):
    wt = tmp_path / "r" / ".git" / "harness" / "wt"
    for name in ("left", "busy", "deep"):
        (wt / name / "src").mkdir(parents=True)
    for n, name in enumerate(("left", "left", "busy", "deep", "gone"), 1):
        saved(crew, "s-5", n, cwd=str(wt / name), asked=f"20261101T00000{n}Z")
    saved(crew, "s-6", 1, lead="%2", cwd=str(wt / "deep"))
    towns = [{"agents": [{"cwd": str(wt / "busy")}, {"cwd": str(wt / "deep" / "src")}]}]
    assert sidebars.crew_history("%1", towns, SERVER)[1] == [("left", str(wt / "left"))]


def test_history_of_an_unreadable_crew_root_is_empty(crew):
    saved(crew, "s-5", 1)
    crew.chmod(0)
    try:
        assert sidebars.crew_history("%1", [], SERVER) == ([], [])
    finally:
        crew.chmod(0o755)


def test_a_round_without_question_md_leaves_no_worktree(crew, tmp_path):
    wt = tmp_path / "r" / ".git" / "harness" / "wt" / "task"
    wt.mkdir(parents=True)
    (saved(crew, "s-5", 1, cwd=str(wt)) / "question.md").unlink()
    assert sidebars.crew_history("%1", [], SERVER) == ([], [])


def test_history_leaves_out_rounds_of_another_tmux_server(crew):
    saved(crew, "s-5", 1, question="now\n")
    saved(crew, "s-5", 2, question="before restart\n", server="1600000000")
    assert [r["task"] for r in sidebars.crew_history("%1", [], SERVER)[0]] == ["now"]


def test_history_leaves_out_rounds_saved_without_a_server_start(crew):
    saved(crew, "s-5", 1, question="now\n")
    saved(crew, "s-5", 2, question="old version\n", server=None)
    assert [r["task"] for r in sidebars.crew_history("%1", [], SERVER)[0]] == ["now"]


def test_history_is_empty_when_the_server_start_cannot_be_read(crew):
    saved(crew, "s-5", 1, server="")
    assert sidebars.crew_history("%1", [], "") == ([], [])


@pytest.fixture
def role_tmux(monkeypatch):
    """tmux for --role: %5 exists, every other pane does not; calls are recorded."""
    calls = []

    def run(args, timeout=None):
        calls.append(tuple(args))
        if args[0] == "display-message":
            return 0, ("%5" if args[3] == "%5" else "") + "\n", ""
        return 0, "", ""

    monkeypatch.setattr(sidebars, "tmux_run", run)
    monkeypatch.setattr(collect, "tmux_run", run)
    return calls


def test_role_sets_the_pane_option(role_tmux):
    assert sidebars.set_role("%5", "總監") == (0, "", "")
    assert role_tmux[-1] == ("set-option", "-p", "-t", "%5", "@party_role", "總監")


def test_empty_role_unsets_the_pane_option(role_tmux):
    assert sidebars.set_role("%5", "")[0] == 0
    assert role_tmux[-1] == ("set-option", "-pu", "-t", "%5", "@party_role")


@pytest.mark.parametrize(
    ("pane", "text", "err"),
    [
        ("5", "x", "not a pane id: 5\n"),
        ("%5x", "x", "not a pane id: %5x\n"),
        ("%6", "x", "no such pane: %6\n"),
        ("%5", "a\nb", f"role has a control character, a line break or {FS}\n"),
        ("%5", "\x1b[31m", f"role has a control character, a line break or {FS}\n"),
        ("%5", f"a{FS}b", f"role has a control character, a line break or {FS}\n"),
        ("%5", "a\u2028b", f"role has a control character, a line break or {FS}\n"),
        ("%5", "a\udcff", "role is not valid UTF-8\n"),
        ("%5", "ab;", "role ends with ;\n"),
        ("%5", "總" * 9, "role is longer than 16 cells or characters\n"),
        ("%5", "a" + "\u0301" * 16, "role is longer than 16 cells or characters\n"),
    ],
    ids=[
        "no-percent",
        "not-digits",
        "missing",
        "newline",
        "escape",
        "separator",
        "line-separator",
        "bad-utf8",
        "trailing-semicolon",
        "too-wide",
        "too-many-marks",
    ],
)
def test_bad_role_or_pane_is_rc_2_and_sets_nothing(role_tmux, pane, text, err):
    assert sidebars.set_role(pane, text) == (2, "", err)
    assert not any(c[0] == "set-option" for c in role_tmux)
