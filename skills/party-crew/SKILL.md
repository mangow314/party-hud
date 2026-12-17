---
name: party-crew
description: Use when you need another coding agent (claude, codex, agy, grok) in the same tmux to work with you, or need to ask an agent already running in a tmux pane and read its report back.
---

# party-crew

Four `party.py` subcommands let you open an agent pane, send it a question, wait for its reply and close it. Run them from inside tmux (`$TMUX_PANE` must be set). `party.py` is `~/.tmux/plugins/party-hud/party.py` if installed through tpm, otherwise the path of your checkout.

The HUD itself only reads. These subcommands open or close a pane or send keys only when you call them; they never write to an agent's files and never use the network.

## When to use which

- `--summon AGENT`: you need a new helper. Opens a pane running `claude`, `codex`, `agy` or `grok` and waits until the agent's process runs there and its screen has stopped changing; it does not check that the agent reads input yet.
- `--ask PANE TEXT`: you have a pane id (from `--summon` or `%N` of a running agent) and want to send it a question. `--ask` and `--report-text` also take the name of the tmux window the agent runs in (such as `lead-hud`), when it is the only agent in windows of that name; otherwise exit 2 and nothing is sent (stderr `no agent in a window named NAME` or `N agents in windows named NAME: …`).
- `--report-text PANE --wait --after EPOCH`: you sent a question and need the answer. Blocks until the agent has finished a report newer than your question, then prints it.
- `--dismiss PANE`: you read the answer and expect no follow-up. Closes a member you summoned.

## Commands

`party.py --summon AGENT [--model MODEL] [--cwd DIR] [--window | --here] [--read-only] [--timeout SEC]`
- Default: a new window in your own detached session `crew-<your pane number>` (created at your window's size if it does not exist yet). That session gets no sidebar; the sidebar lists the member under you. `--window`: a new window in your session. `--here`: a split beside your pane. `--window` and `--here` together exit 2.
- Working dir `--cwd` (default: current).
- `--summon` only opens a pane running the agent. Whether it asks permission and what it allows is the user's setting in that agent; you neither set nor bypass it.
- `--read-only`: starts the agent read-only. Only `codex` is enforced by the system (`codex -s read-only`). `claude` starts in the user's own permission mode without its file-editing tools (`--disallowedTools Edit,Write,NotebookEdit,…`) and without the tools that send or publish outside the machine (Gmail send/reply/forward, Discord and Telegram replies, claude.ai artifact and Docs writes, `CronCreate`, `RemoteTrigger`, `PushNotification`, `SendUserFile`; MCP tools not on that list stay); Bash stays and can still write wherever the user's permission settings and sandbox allow, so this is not enforced read-only. `grok` and `agy` start in their own plan mode: the agent refuses edits itself, nothing enforces it. Plan mode can stop a member midway: `agy` still asks permission for each shell command (the HUD shows it as waiting). `codex` can stop too, when it asks the user to approve a command its read-only sandbox blocks (also shown as waiting).
- `--model MODEL`: starts the agent on that model through its own option (`claude --model`, `codex -m`, `agy --model`, `grok -m`); works with `--read-only`, `--cwd`, `--window` and `--here`. Omit it for the agent's default. The name is not checked: a model the agent refuses at startup ends like any failed start (exit 2, stderr `no such pane: PANE`). The model is saved as `model` in each round's `meta.json`. `--model` without `--summon` exits 2; it cannot change a member that is already running.
- Review: pass `--read-only` to `codex`; to have it change code, do not. For `agy` and `grok` you may omit it and write "do not edit files" in the question; then only the user's permission settings in that agent stop an edit.
- stdout: the new pane id, e.g. `%12`. `--timeout` default 60.
- A member that was itself summoned (its pane has a lead that still exists) gets exit 6 and no pane is opened: stderr `PANE is crew of LEAD: report to your lead instead of summoning`. If the lead's pane is gone, it works as usual.
- Exit: 0 ready, 2 bad arguments, unknown agent, not in tmux, tmux failure, or the new pane closed before it was ready (stderr `no such pane: PANE`), 3 timeout, 6 the rules do not allow it (stderr says which one).

`party.py --ask PANE TEXT`
- Pastes TEXT into the agent's pane as one paste (several lines included) and presses Enter.
- stdout: the time sent (epoch seconds). Keep it for `--after`.
- Refused with exit 6 and nothing is sent, stderr says which: the pane is a member of another lead whose pane still exists (`PANE is crew of LEAD`), or it waits for input and has not answered its newest turn (`PANE: waiting for input, not sent`; agy and grok: whenever they wait). A member that waits only because of its usage limit can be asked. Your own members, agents with no lead and members whose lead pane is gone can be asked.
- Exit: 0 sent, 2 bad or missing pane, a window name no single agent has, or tmux failure, 4 pane is not a known agent, 6 the rules do not allow it (stderr says which one).

`party.py --report-text PANE --wait --after EPOCH [--through-input] [--timeout SEC]`
- Waits while the agent is working, has subagents running, or has a finished subagent whose result its main conversation has not answered yet, and until a report newer than EPOCH exists, then prints it. `--after` requires `--wait`. `--timeout` default 600.
- Without `--after` it prints the current report (add `--wait` to let the agent finish first).
- If the agent is waiting for input and has no report newer than EPOCH, it returns 7 at once: stdout is the last 20 non-empty lines of the pane's screen, stderr `PANE is waiting for input`. This also covers agy and grok. It needs a snapshot taken after your question, so right after `--ask` it can take a moment.
- `--through-input` (needs `--wait --after`) never returns 7: while the agent waits for input with no report newer than EPOCH it keeps waiting, until such a report exists (0; agy and grok: until they stop waiting), a usage limit (8) or the timeout (3).
- This holds while the member has subagents running or a finished subagent's result not yet answered: waiting for input with no newer report still gives 7. Once it has a report newer than EPOCH, the wait goes on until the subagents are done and their results are handled, unless a subagent stops at a permission prompt: then the member shows as waiting and 7 comes at once, also with `--wait` alone. `--ask` refuses such a member (6) so the question does not land in the prompt.
- If the newest turn of a claude or codex member ended on its usage limit, `--wait` returns 8 at once: stdout is the agent's limit message, stderr `PANE hit a usage limit`. With `--after`, only a limit hit after EPOCH counts.
- Exit: 0 printed (a known agent with no report: empty stdout, stderr `no report for PANE`), 2 bad arguments, missing pane or a window name no single agent has, 3 timeout, 4 not a known agent, 7 waiting for input (never with `--through-input`), 8 hit a usage limit.
- Only claude and codex reports carry a time. For agy and grok, `--after` only waits for a snapshot newer than EPOCH in which the agent is not working, so it can print the pane's lines from before the agent started. Prefer codex or claude when you need this round's answer.

`party.py --dismiss PANE`
- Closes the pane of a member you summoned (its lead is your pane). When it was the last pane of the `crew-` session, tmux ends that session.
- Refused with exit 6, stderr says which: the member was not summoned by you, it is still working (or has subagents running, or a finished subagent's result its main conversation has not answered yet; stderr `PANE: still working`), it waits for input (`PANE: waiting for input, not dismissed`), or it is done and you did not read its report (run `--report-text` first).
- Exit: 0 closed, 2 not in tmux, bad or missing pane, tmux could not close the pane, 4 not a known agent, 6 the rules do not allow it (stderr says which one).

`party.py --list --json`
- Only reads. Prints every agent as one JSON array, one object per agent with `pane`, `kind`, `name`, `status`, `cwd`, `lead` (the lead's pane id, `null` for an agent with no lead) and `role` (the pane's role label, `null` without one).
- Exit: 0 printed, 2 when only one of `--list` and `--json` is given.

## Example

Run each step as its own command and copy the value it prints into the next one:

```sh
python3 ~/.tmux/plugins/party-hud/party.py --summon codex --read-only
# prints %12
python3 ~/.tmux/plugins/party-hud/party.py --ask %12 'Review src/foo.py for race conditions and report findings'
# prints 1762680000.5
python3 ~/.tmux/plugins/party-hud/party.py --report-text %12 --wait --after 1762680000.5
# prints the report
python3 ~/.tmux/plugins/party-hud/party.py --dismiss %12
```

## Acting as lead

- Each member has one lead; do not send it a second question before you read the reply to the first.
- Make the first line of the `--ask` text a short task name, then the question or the brief path on the next lines. When the member is not in a task worktree, that line is the round's title in Party Select's `past rounds`; a first line like `Read /path/brief.md` makes every round look the same.
- Answer a member yourself only when the answer is in scope, already covered by what the user asked, and easy to undo. Anything that needs the user's approval (permissions, skipping hooks, pushing, deleting) goes to the user, whether it comes as a prompt or as text.
- Send the first question once `--summon` returned 0; send each later question only when the member's last `--report-text` returned 0. An agent that is slow to start may miss a first question sent right after `--summon`. For codex, agy and grok, `working` in `--list --json` only says the screen changed in the last few seconds, so it does not show that the question arrived. Give the first `--report-text PANE --wait --after EPOCH` a short `--timeout` (60): for claude and codex, exit 3 while `--list --json` shows the member not `working` means no answer is coming, so send the question again. Never use text or keys to answer a permission prompt. Exit 7 means the member waits for input: show the user the printed lines, then run the same `--report-text` with `--through-input` in the background, so the answer still reaches you once the user has answered the prompt. Exit 8 means the member hit its usage limit: take the printed message to the user and do not ask that member again until the user says so; asking again only gives 8 again.
- When a member is blocked on the user, ask the user right away and keep doing work that does not depend on the answer. Merge questions you can ask together: at most two options and your pick.
- For review questions, ask the member to answer directly rather than propose a plan (a member in plan mode may otherwise stop on a plan approval). Even when asked this way, a member in plan mode can still stop on a plan approval prompt: `--report-text` then returns 7 and the printed lines hold its conclusion. Hand them to the user as for any exit 7; do not approve with keys.
- For review questions, ask the member to list what it checked and what it did not check, and to give `path:line` for each finding. Treat a finding without a location as unconfirmed: open the file and check it yourself before you use it.
- Dismiss a member only after you checked its report and expect no follow-up. Timeout, exit 7, exit 8, or exit 5 does not mean done.
- `--dismiss` exits 6 for a member that waits for input: answer it or take it to the user first. Do not dismiss right after `--ask`: the HUD may still show the member idle for about two seconds.

## Working as a member

- Do the one thing your lead asked. When you cannot finish it, or need someone else, say in your reply who you need and for what, then end the turn.
- Do not run `--summon`: it exits 6 while your lead's pane exists. Your lead decides whether to bring someone in, and takes what it cannot settle to the user.

Claude Code's Bash sandbox blocks the tmux socket (`Error connecting to /tmp/tmux-…/default (Operation not permitted)`). The user can allow these commands with `sandbox.excludedCommands`, which matches the command text: the line has to start with `python3` and the path as listed (no shell variable for the path), every command in the line has to match, and a line with `$(...)`, a redirect or `cd` stays in the sandbox. So run one step per call, as above. Put the question in single quotes so the shell does not expand backticks or `$` in it. If you still get the error, report it to the user instead of working around it.

`--report-text --wait` can block until `--timeout` (default 600 seconds), and a shell tool with a shorter command limit kills it first (Claude Code's Bash: 2 minutes by default, 10 minutes at most). Do one of: set the tool's timeout to at least `--timeout`; run it in the background; or pass a smaller `--timeout` and call it again on exit 3 (3 does not mean the member finished or failed).

Every round is saved under `${XDG_STATE_HOME:-~/.local/state}/party-hud/crew/<start time UTC>-<pane id>/round-NNN/` (`question.md`, `reply.md`, `meta.json`); `--summon` deletes sessions older than 14 days. Exit 5 from `--summon`, `--ask` or `--report-text` means the action was done but saving the round failed (see stderr).

Check the exit code of each step: 2 with stderr `no such pane: PANE` means the member's pane is gone (its agent exited or the pane was closed): tell the user and summon again; 3 from `--summon` or `--report-text` means it timed out and the pane may still be alive; 4 means the pane is not an agent; 6 means a rule refused it, read stderr; 8 from `--report-text` means the member hit its usage limit, take it to the user and do not retry.
