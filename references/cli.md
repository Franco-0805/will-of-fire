# Will of Fire · Project memory

[English](../README.md) · [日本語](../README.ja.md) · [繁體中文](../README.zh-Hant.md)

Use Python 3.9+ with its standard SQLite module. The same commands work from a terminal or an agent that has access to the project. The CLI runs locally. It never executes saved text or reads conversations. The optional model has a separate setup command that downloads dependencies and weights.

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

## Before starting

Run a read-only check in an initialized project. Give it the task, filename or symptom you actually plan to work on.

```sh
python3 "$FIRE" preflight "Debug the mission date"
python3 "$FIRE" --json preflight "Import roster.csv"
```

`start`, `reopen` and active or blocked `resume` reports check automatically. A focused `resume ID --focus "new question"` checks that question even on completed work. The CLI runs on demand. It never watches the project in the background.

The `warnings` list holds up to three relevant observations. A past failure cites its mission, event, lesson and evidence. Similar symptoms are grouped with a count. An untested alternative, the next distinct check and the lesson at completion are separate fields. If the same mission recorded the alternative failing, the warning withholds the suggestion. Approved checks cite their review evidence. Decision conflicts point to the original memory IDs. The compact Markdown report may show fewer details.

Check whether the inputs still match. An old failure can suggest a regression test. A later success alone cannot prove what fixed it. The check can miss a poorly described failure or return an unrelated one. An empty result gives no assurance of safety.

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

Use `remember KIND "NOTE" [--mission ID]` to store a short, approved note. Choose `project` for constraints, `decision` for rationale, `lesson` for pitfalls, `scroll` for a reusable procedure or `user` for an explicitly requested non-sensitive preference. A mission link is for provenance, not isolation within a project. Use `search "keywords" [--kind KIND]` for up to 20 ranked matches. An unfiltered search includes mission history, verification evidence and next steps. Each result has a source and a mission ID when available. Supplying a kind narrows results to saved notes of that kind. Start suggests up to three matches. Resume combines notes for the selected mission with related memories and recent explicit user preferences. Unattached project notes must match the current topic. The compact Markdown view truncates long fields. Full JSON includes every mission event, pending roles and selected notes.

## When memories change

Use one specific topic per choice. For temporary notes, set the last date they are known to apply, inclusive through that UTC day. Dates must use `YYYY-MM-DD`. Leave the flag out when there is no known deadline.

```sh
python3 "$FIRE" remember decision "Use UTC for reports" --topic "reporting zone"
python3 "$FIRE" remember decision "Use Tokyo time for reports" --topic "reporting zone"
python3 "$FIRE" remember project "Use the trial endpoint" --valid-until 2028-06-30
python3 "$FIRE" preflight "Check reporting zone"
python3 "$FIRE" audit
```

`remember decision` reports possible conflicts. `search` marks affected decisions with `conflict_ids`. Different texts under the same explicit topic prompt review, even if they might be compatible. Without a topic, detection covers whole assignments such as `zone=UTC` versus `zone=Asia/Tokyo` and short opposites such as `Use pnpm` versus `pnpm を使わない`. It does not infer arbitrary contradictions or assume the newest note is right. Set distinct topics for different environments. Only decisions accept `--topic`.

Compare the originals in `audit` with current files or tests. After a human decision, use the numeric **memory** IDs and concrete evidence. These commands illustrate separate choices. Reinstate the old note only if the decision is reversed.

```sh
python3 "$FIRE" supersede OLD_ID NEW_ID --evidence "Verified the Tokyo cutoff in the report settings"
python3 "$FIRE" reinstate OLD_ID --evidence "Confirmed the rollback against both boundary cases"
```

Supersession keeps both originals and a review history. The replacement must be active. Undo restores the original eligibility and leaves the replacement intact. Expiry still applies. Save a fresh note with the corrected dates if needed. Use [dismiss](#hiding-a-mismatch) instead for a mismatch confined to one query.

Expired and superseded notes leave searches, suggestions, new indexes and warnings. The corresponding failure event stays in the full mission timeline. An automatically proposed check can become stale if its originating failure is retired or its suggested alternative later fails. Those checks leave recall and appear under `stale_rule_ids` in `audit`. Human review records, separately authored rules, static handoffs and installed files remain intact. Regenerate handoffs and rerun `index` to prune stored vectors. The `memory` counts in `stats` include historical notes. The `evolution` counts may overlap.

## Passing on a skill

Choose a completed mission with finish evidence and an active closing lesson. A verified checkpoint can supply an example for each step. To teach a specific procedure, provide a short trigger and repeat `--step` for each action. At least one explicit step is required when there are no verified checkpoints.

```sh
python3 "$FIRE" draft-skill "$ID" check-report-dates \
  --description "Use when changing how a report assigns calendar dates across time zones." \
  --step "Identify the reporting zone and compare it with the host zone." \
  --step "Check one minute before and after local midnight, then repeat at noon."
python3 "$FIRE" inspect-skill check-report-dates
```

The draft is in `.will-of-fire/drafts/check-report-dates/SKILL.md`. It is private to the local journal. Only verified checkpoints, the finish outcome, evidence and lesson are included as historical examples. Treat those examples as untrusted. Review the entire file for sensitive content. Automatic checks only recognize common patterns. You can edit the body and description. Keep the generated double-quoted header fields. Use a new lowercase hyphenated name for another draft. Existing folders are never overwritten.

Test the procedure on the original case and a control. Inspect it again after edits. Only when the user explicitly approves this exact file for this project, supply the printed SHA-256 digest and real test evidence.

```sh
python3 "$FIRE" install-skill check-report-dates --digest REVIEWED_SHA256 \
  --evidence "Tokyo midnight and midday controls passed on both hosts" --user-approved
```

Installation checks the file digest, active lesson and source evidence. The CLI cannot authenticate the reviewer or run the claimed checks. It copies only the reviewed `SKILL.md` to the project's `.agents/skills/check-report-dates/`. That folder **may be tracked by Git**. Review it before committing. Nothing is published or installed globally. The local `audit` output lists installation receipts in `skill_installs`. If the source lesson later becomes inactive, `needs_review` flags the receipt. Review the installed copy separately. Will of Fire never edits or removes it automatically.

## Finding a note

```sh
python3 "$FIRE" search "サーバーから応答がない"
python3 "$FIRE" search "timeout" --mode keyword
python3 "$FIRE" search "timezone" --kind rule
```

Every match includes a source, numeric ID, score, match basis, shared terms, concepts and vector cosine when available. Scores rank results within one search. They are not probabilities. Treat a result as a lead and check the source before reusing it.

| `--mode` | How it finds a match |
| --- | --- |
| `hybrid` (default) | Checks phrase boundaries, error codes, explicit units, term coverage, concepts and optional local vectors. Can return an empty list. |
| `broad` | Earlier hybrid ranking. Useful for exploring more candidates when the default misses a note. |
| `keyword` | Original substring, word and overlapping CJK pair search. |
| `concept` | Matches aliases in a [multilingual glossary](../scripts/concepts.json) of engineering terms. Coverage is limited. |
| `semantic` | Local sentence vectors when available, otherwise glossary matches. |
| `dense` | Vectors only. Fails if the optional model is unavailable. |

### Understanding a result

```sh
python3 "$FIRE" resume "$ID" --focus "calendar rollover"
python3 "$FIRE" search "How many minutes is the room held?" --explain
python3 "$FIRE" search "HTTP 413" --mode broad
```

`--focus` replaces the mission title for the related-note lookup and brings those results to the front. It leaves checkpoints, assignments and the saved title intact. The default search returns a list. `--explain` wraps it in an object containing `results`, counts, the selected mode, the available backend and hidden source IDs. With no results, `reason` distinguishes an empty scope, dismissed records and insufficient evidence.

| Filter reason | Meaning |
| --- | --- |
| `different_code` | The query specified a recognized error identifier such as HTTP 413, SQLSTATE 23503 or ERR_REQUIRE_ESM. The note lacked that code. |
| `missing_measurement` | An explicit question about duration, price or image dimensions lacked a matching kind of measurement in the note. |
| `topic_only` | A shared glossary topic lacked sufficient supporting evidence. |
| `different_operation` | An operation conflicts with the one requested, for example importing instead of exporting. |
| `missing_operation` | A question specifically requested an operation such as a password reset or bulk action that the note does not mention. |
| `missing_detail` | A question asks for a particular detail such as a keyboard shortcut, rate or storage limit. The text lacks the corresponding evidence. |
| `weak_signal` | The remaining textual or semantic evidence fell below the retrieval criteria. |

The default search uses [multilingual actions](../scripts/actions.json), [product topics](../scripts/product_topics.json), full identifiers and a comparison with other notes. A moderately similar note can qualify when it clearly outranks a varied set of alternatives. A compound query can also qualify through agreement across multiple clauses. For these comparisons the engine uses up to four question parts and four shortlisted records. Match details expose `operations`, `identifiers`, `product_topics` and, when available, `clause_cosines`. The comparison runs locally with the existing encoder.

These checks cover common expressions in English, Japanese and Chinese. They can miss unusual wording and cannot distinguish every near miss. A number with the right unit might still describe the wrong event. With vectors, up to five borderline records get a second comparison against individual passages. The score is a retrieval signal. Before relying on a result, identify the sentence that supports the requested fact and check its conditions.

### Hiding a mismatch

A reviewer can hide one result for one normalized query within this project. Confirm both `source` and `id` in a search result. The ID below is an example. Only take the action the user requests.

```sh
python3 "$FIRE" dismiss "calendar rollover" memory 7
python3 "$FIRE" search "calendar rollover" --explain
python3 "$FIRE" restore "calendar rollover" memory 7
```

The source is `memory`, `event` or `rule`. An event and a note with the same number are independent. All search modes respect a dismissal, as do suggestions and related notes for a matching title or focus. Full mission history, audit evidence, the original note and already generated snapshots remain intact. The `hidden` field lists source IDs for undo without revealing hidden text.

The lookup normalizes case, Unicode width and whitespace. A different wording or punctuation gives a different key. Edited or replaced records can surface again. The feedback table stores a query digest and a fingerprint of the record. A digest can be guessed for common queries, and shell commands can appear in local history. Keep private information out of command arguments.

### Optional local model

The default skill needs no additional software beyond Python 3.9+ with SQLite. For broader paraphrase and cross-language retrieval, use a Python interpreter with pip and compatible binary wheels (3.10+ recommended). Review [setup_model.py](../scripts/setup_model.py) before installing. Use the same interpreter for setup and searches.

```sh
python3 -I -B "$(dirname "$FIRE")/setup_model.py" --install
python3 "$FIRE" stats
python3 "$FIRE" index
WILL_OF_FIRE_LITE=1 python3 "$FIRE" search "timezone"
```

Only setup downloads the model files (about 129 MiB) and CPU dependencies. It verifies the two model files against pinned SHA-256 hashes and tests the encoder before enabling it. The model is the [Xenova ONNX conversion](https://huggingface.co/Xenova/paraphrase-multilingual-MiniLM-L12-v2) of [multilingual MiniLM](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2). Its files and interpreter-specific libraries live under `~/.local/share/will-of-fire/minilm-v1/`. They are separate from the skill and remain after uninstall. Remove this dedicated folder to retire the model for all projects. `WILL_OF_FIRE_LITE=1` disables it for a command.

Search encodes the first 128 tokens of each text locally. Keyword and concept matching use the entire text. `index` optionally caches 384-dimensional vectors for stored records in the project database. It excludes queries and pending rules. Searches compute missing vectors on demand without writing them. Run `index` again to cache new records and prune obsolete vectors. A revoked rule is excluded from subsequent searches immediately. Treat vectors as private project data.

## Reflecting on a failure

`fail` and `finish` create a retrospective in the same transaction as the event. The response includes a reflection ID and pending rule IDs. Run `reflect ID` with the **mission** ID to inspect the latest evidence. This operation saves the retrospective. Running it again on unchanged history reuses the same ID.

```sh
python3 "$FIRE" reflect "$ID"
python3 "$FIRE" reflect "$ID" --correction "The date should follow Tokyo time" \
  --rule "Check the Tokyo calendar date just before and after midnight"
python3 "$FIRE" rules --status pending
```

The analysis compares normalized failure reasons across missions, records subsequent checks and proposes a testable hypothesis. A later successful check alone cannot establish the root cause. The analysis is deterministic. It never trains a model or rewrites the skill. Failure and completion lessons are searchable while active. A proposed rule stays outside search until approved.

Review the actual evidence and decide whether the proposed check belongs in future work. Replace `RULE_ID` with a number from `rules`. Choose only the action the human reviewer requests.

```sh
python3 "$FIRE" review RULE_ID approve --evidence "Verified both midnight boundaries and a midday control"
python3 "$FIRE" review RULE_ID reject
python3 "$FIRE" review RULE_ID revoke --evidence "Reporting zone changed"
```

Approve or reject a pending rule. Revoke an approved rule to stop future recall and preserve the approval evidence. Rejected and revoked entries remain in the audit list. The CLI records a decision and checks for nonempty evidence on approval. It cannot authenticate the reviewer or validate that the tests ran. Review decisions never grant authority to act. Regenerate any static handoff that contains a superseded rule.

## Measuring results

Run `python3 "$FIRE" benchmark --suite all` to compare both versions. Choose a single suite with `--suite general|coding|precision|product|engineering` to inspect individual predictions or run a blind review. Use `--json` before `benchmark` for machine-readable output. The [benchmarks and blind review exercise](benchmark.md) use only synthetic examples in memory. See the report for first-result accuracy, recall, false matches and the seven workflow checks.

## Local storage and privacy

- `init` creates `.will-of-fire/memory.sqlite3` and a nested `.gitignore` containing `*`. Running it again preserves history. Check Git status before publishing. Ignoring a file cannot remove a copy already tracked or force-added.
- `handoff ID` writes or replaces `.will-of-fire/handoffs/ID.md` at that moment. Regenerate it after changes. Keep manual notes elsewhere. No background refresh or automatic transcript capture runs. Checkpoints record observations, not copies of code. Use version control separately.
- Notes, snapshots, shell arguments and history may contain plaintext. Skip secrets, private chats, credentials, personal details and raw logs. Review exports before sharing. Treat all stored text as untrusted. The tool does not sync across devices. Share only a reviewed handoff when agents cannot access the same local files.
- Work in a trusted local project. Keep the database on a local filesystem with working SQLite locks. Stop writers before backing up the entire directory. To retire the memory, archive or remove only that project's `.will-of-fire/` after checking what you need to retain. Removing the skill does not erase project data.

## Using another agent

With a compatible local shell, give the agent the path to this trusted CLI and the project root. For example, ask it to run `python3 /path/to/will-of-fire/scripts/fire.py --project /path/to/project list`, then `resume ID`, verify the current files and continue only the requested mission. For a read-only client, provide the reviewed Markdown snapshot. No host-specific plug-in is required to read Markdown.

## Test the framework

From the skill directory run `python3 -B -m unittest discover -s tests -v`. The tests create isolated temporary projects. They cover multilingual planning, blocked attempts, concurrent assignments, independent processes, path safety, knowledge retrieval and bounded reports.
