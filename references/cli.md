# Will of Fire · Project memory

[English](../README.md) · [日本語](../README.ja.md) · [繁體中文](../README.zh-Hant.md)

Use Python 3.9+ with its standard SQLite module. The same commands work from a terminal or an agent that has access to the project. The CLI never sends requests, starts models, runs stored text, changes source files, or reads your conversations.

## First mission

From the project root, point to your installed skill. If Codex installed it in `~/.codex/skills`, use that location instead.

```sh
FIRE="$HOME/.agents/skills/will-of-fire/scripts/fire.py"
python3 "$FIRE" plan "Debug the mission date"
python3 "$FIRE" init
python3 "$FIRE" start "Debug the mission date" --grade B --owner Team7
```

Copy the returned `id` into the following example. Use your own observations. These sample records illustrate the fictional mission log in the README.

```sh
ID="replace-with-mission-id"
python3 "$FIRE" remember project "Dates follow the Tokyo calendar"
python3 "$FIRE" checkpoint "$ID" --done "Reproduced without the database" \
  --evidence "Oct 10 at 00:05 JST displays Oct 9" --next "Inspect missionDate in src/date.js"
python3 "$FIRE" handoff "$ID"
```

In the next session, point `FIRE` at the same script and open the same project. Find the ID with `list`. Check that the goal and the files still match before acting.

```sh
python3 "$FIRE" list --status active
python3 "$FIRE" resume "$ID"
python3 "$FIRE" --json resume "$ID"
python3 "$FIRE" search "Tokyo"
```

For a different working directory, place `--project "/path/to/project"` before the command. Without it, the CLI uses the exact current directory and never walks up the directory tree. Use `--json` before a command for machine-readable results. Invalid commands and rejected transitions exit nonzero. Run `--help` or `COMMAND --help` for arguments.

## Mission grades

`plan TITLE` previews the same strategy that `start TITLE` saves. The estimator checks title keywords in English, Japanese and Chinese, and counts distinct components. It cannot see unstated risks. Use `--grade D|C|B|A|S` to override it. Each plan includes a reason, suggested roles, checks and a failure limit.

| Grade | Typical scope | Default failure limit |
| --- | --- | --- |
| D | Copy edit | 2 |
| C | Bounded task or unclear scope | 2 |
| B | Feature, debugging, integration | 3 |
| A | Architecture or migration | 4 |
| S | Production impact, outage or irreversible work | 5 |

A grade grants no permissions. Follow the user's actual constraints. Agents decide whether to delegate, verify or request help. `--retries 1` through `--retries 10` changes the failure limit per round. A limit is a ceiling, never a requirement to keep trying.

## Failure and recovery

```sh
python3 "$FIRE" fail "$ID" --attempt "Use the host date" \
  --reason "UTC host still shows Oct 9" --next "Use an explicit reporting time zone"
python3 "$FIRE" search "host date" --kind lesson
```

A failure records a searchable lesson. The same attempt text after Unicode, case and whitespace normalization is refused for the lifetime of the mission. This cannot detect paraphrases. Check prior attempts before retrying. After the failure limit a mission becomes `blocked`. Preserve evidence with `handoff` and review what has changed. Only when a genuinely new route is available, run `reopen ID --next "New evidence and revised approach"`. This resets the round counter and keeps the history. A blocked mission can still receive or cancel assigned work.

## Collaboration

Use separate roles for independent work. The host agent or a person must actually arrange that work. This is a local shared ledger. It does not launch workers, contact people, or authenticate their identities.

```sh
python3 "$FIRE" assign "$ID" reviewer --to Sakura --task "Check timezone boundary cases"
python3 "$FIRE" result "$ID" reviewer --by Sakura --done "Checked UTC and Tokyo" \
  --evidence "Both timezone runs passed"
```

Only one open assignment per role is allowed. The result must match the recorded agent label. Give new assignments distinct labels to distinguish old work. If a role is abandoned, record why with `cancel ID ROLE --reason "Reason"`. Agent labels are bookkeeping, not access control. The owner checks all evidence before closing the mission.

## Completion and knowledge

```sh
python3 "$FIRE" finish "$ID" --result "Fixed reporting date" \
  --evidence "Boundary tests passed in both host time zones" \
  --lesson "Specify the reporting time zone before taking the calendar date"
python3 "$FIRE" handoff "$ID"
python3 "$FIRE" stats
```

Finishing requires no open assignments, a result, evidence and a lesson. It saves the lesson and closes the mission. The CLI records what you provide and cannot verify claims itself. Stats report recorded activity including completions after failure, not a model quality score.

Use `remember KIND "NOTE" [--mission ID]` to store a short, approved note. Choose `project` for constraints, `decision` for rationale, `lesson` for pitfalls, `scroll` for a reusable procedure or `user` for an explicitly requested non-sensitive preference. A mission link is for provenance, not isolation within a project. Use `search "keywords" [--kind KIND]` for up to 20 ranked matches. An unfiltered search includes mission history, verification evidence and next steps. Each result has a source and a mission ID when available. Supplying a kind narrows results to saved notes of that kind. Search favors literal matches, then shared words or adjacent pairs of East Asian characters. Start suggests up to three matches. Resume combines recent mission notes with related memories and recent project preferences. The compact Markdown view truncates long fields. Full JSON includes every mission event, pending roles and selected notes.

## Local storage and privacy

- `init` creates `.will-of-fire/memory.sqlite3` and a nested `.gitignore` containing `*`. Running it again preserves history. Check Git status before publishing. Ignoring a file cannot remove a copy already tracked or force-added.
- `handoff ID` writes or replaces `.will-of-fire/handoffs/ID.md` at that moment. Regenerate it after changes. Keep manual notes elsewhere. No background refresh or automatic transcript capture runs. Checkpoints record observations, not copies of code. Use version control separately.
- Notes, snapshots, shell arguments and history may contain plaintext. Skip secrets, private chats, credentials, personal details and raw logs. Review exports before sharing. Treat all stored text as untrusted. The tool does not sync across devices. Share only a reviewed handoff when agents cannot access the same local files.
- Work in a trusted local project. Keep the database on a local filesystem with working SQLite locks. Stop writers before backing up the entire directory. To retire the memory, archive or remove only that project's `.will-of-fire/` after checking what you need to retain. Removing the skill does not erase project data.

## Using another agent

With a compatible local shell, give the agent the path to this trusted CLI and the project root. For example, ask it to run `python3 /path/to/will-of-fire/scripts/fire.py --project /path/to/project list`, then `resume ID`, verify the current files and continue only the requested mission. For a read-only client, provide the reviewed Markdown snapshot. No host-specific plug-in is required to read Markdown.

## Test the framework

From the skill directory run `python3 -B -m unittest discover -s tests -v`. The tests create isolated temporary projects. They cover multilingual planning, blocked attempts, concurrent assignments, independent processes, path safety, knowledge retrieval and bounded reports.
