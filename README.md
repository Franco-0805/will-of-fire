<p align="center">
  <strong>English</strong>　·　<a href="README.ja.md" lang="ja">日本語</a>　·　<a href="README.zh-Hant.md" lang="zh-Hant">繁體中文</a>
</p>

![Naruto offers Sasuke his scratched Leaf headband at sunset in the Valley of the End.](assets/valley-of-the-end.png)

# 🔥 Will of Fire

**A Codex skill for the teammate who comes back tomorrow. Sometimes that’s you.**

[Install](#install) · [Try it](#try-it) · [Read the skill](SKILL.md)

**Pick up a mission in a fresh chat.** Once installed, try this in a project you trust.

```text
$will-of-fire Initialize local project memory. Start a mission to check the setup
instructions, verify what you can, and leave a checkpoint and handoff.
```

In a new chat in the same project, ask `$will-of-fire Resume the setup mission. Show me what was verified and what remains.`

The optional [CLI](references/cli.md) stores plaintext in a Git-ignored `.will-of-fire/` folder. It suggests a grade from D to S, tracks attempts and role assignments, and saves lessons for future searches. Everyday use works offline. Nothing syncs in the background or launches an agent.

**Try asking in different words.** A teammate recorded an API `timeout`. Can you find the note by asking in Japanese why the server stopped responding? [Try a search or review a failure](#search-and-review).

---

> **[Where the leaves dance, the fire burns on.](https://naruto-official.com/en/news/01_1287)**

## What Is the Will of Fire?

I keep coming back to one question. Why did Naruto love the Hidden Leaf?

The night the Nine-Tails attacked, his parents gave their lives to protect him and the village. Yet in the very village they died defending, Naruto grew up cold-shouldered and alone. He had every reason to hate the world. Somehow, he became the one who would give everything to protect it.

Maybe the answer lies in the moment Iruka took a shuriken meant for him.

It’s there in the way Kakashi treasured his comrades. In the dream Jiraiya held on to until his last breath. In the love Minato and Kushina left their son. And in the hope that Itachi Uchiha, after all the darkness he had lived through, still placed in the next generation.

How long can one person’s will live on?

Jiraiya fell in the Hidden Rain. A blond kid inherited his ninja way and carried it all the way to Nagato.

A few words from Obito changed the course of Kakashi’s life. Through Kakashi, they reached every member of Team Seven.

Asuma never got to see his daughter grow up. But he left behind a student named Shikamaru who finally understood who the king on the shogi board really was.

Long after the people who lit our way are gone, we can still see their fire burning in someone else.

That’s what the Will of Fire means to me.

**The courage to strike a flame in the dark.**

**The resolve to change the world even after you’ve seen how cruel it can be.**

**The determination to cut a path for those who come after you, even when you know you may never reach the end.**

Sooner or later, we’ll face something beyond our strength. We’ll fail. We’ll lose our way. We’ll lose people we love. There will be days when we want to give up.

But someone can still get back up, take what we learned, pick up the dreams we left unfinished, and push toward a future we were told we’d never see. What one generation couldn’t finish, the next may yet bring to life.

The boy who couldn’t pull off a simple Clone Jutsu became the Seventh Hokage.

So why are we in such a hurry to decide how far we can go?

> **“I say what I mean, and I never go back on my word. That’s my ninja way!”**<br>
> — [Naruto Uzumaki](https://naruto-official.com/news/01_1643), freely translated

---

## Why We Built This Skill

We want to bring that spirit to AI.

We want every agent to have the tenacity to face a hard problem, the courage to take responsibility, and the foresight to pass on what it learns.

A failed attempt can be the beginning of a breakthrough.

One person’s exploration can spare the next a hundred dead ends.

Where one agent stops, another can begin.

We want every task to leave the next person with more knowledge, a better way to work, and the chance to go further.

One day the model may be replaced, the conversation cleared, the context forgotten. If we leave behind what we tried, what worked, and what we learned, the next person can build on everything it took to get here.

**No effort wasted. No knowledge lost. No one left behind.**

---

<p align="center">
  <strong>A session may end.<br>
  A model may change.<br>
  But the Will of Fire lives on.</strong><br><br>
  🔥
</p>

---

## Try it

Try this in a project with a failing test.

```text
$will-of-fire I need to stop for tonight. Check the failing test and leave
me a note in HANDOFF.md so I can pick this up tomorrow. Don't change the code.
```

<details>
<summary>See an example handoff for a fictional Team Seven mission log</summary>

> **HANDOFF.md · Mission reports dated one day early**
>
> **Reproduce** — Run `TZ=Asia/Tokyo node --test test/mission-date.test.js`. A report filed at 00:05 on October 10 shows up under October 9.
>
> **Already checked** — The saved timestamp is correct. I reproduced the bug by calling `missionDate()` directly, without the database.
>
> **Start here tomorrow** — In `src/mission-date.js`, check the call to `toISOString()`. It converts the time to UTC before we take the date. Confirm whether reports should use the village’s time zone or the reader’s before changing it.

</details>

A handoff works across sessions when the next session can read the note. Ask it to start with `HANDOFF.md`.

Sometimes you just want someone to hear you. That counts too.

```text
$will-of-fire My teammate left today. We built this together. No advice yet, please.
```

## The next midnight

Imagine Team Seven fixes that date bug. Three months later, someone adds a monthly report. Their first test passes. It’s two in the afternoon.

**What would have helped them at that moment?** A note from the last person who stayed up tracing a missing day.

> At 00:05 in Tokyo, the old report still showed yesterday. Try a case on each side of midnight. Check which time zone this report uses.

In a project with recorded missions, `start` and `resume` surface relevant past failures and what was checked afterward. [Check first](references/cli.md#before-starting) without creating a mission.

```text
$will-of-fire Before I change the monthly report, check past date failures.
What did we observe, and what should we test first?
```

Suppose two decisions now specify different reporting zones. [Review both](references/cli.md#when-memories-change) before replacing either. The original stays available. If the midnight test belongs in every future review, [draft a reusable skill](references/cli.md#passing-on-a-skill) from the completed mission. Test it and approve the exact draft before installing it in this project.

## Search and review

In an initialized project, try a note in one language and a question in another. The built-in glossary connects these two phrases even without a model.

```sh
FIRE="$HOME/.agents/skills/will-of-fire/scripts/fire.py"
python3 "$FIRE" remember lesson "API timeout after three seconds. Check the retry limit."
python3 "$FIRE" search "サーバーから応答がない"
```

**A related note can still be the wrong answer.** Imagine asking how long a room stays reserved when the organizer is late. The only note explains how to release it early. Will of Fire checks what the note actually supports and leaves the grace period unknown.

```text
$will-of-fire Find the rule for late arrivals. Show me the passage that
answers the question. If the notes only cover early departures, say so.
```

A search for importing records can turn up a familiar export script. The skill checks for conflicting operations, recognizes complete identifiers such as `--dry-run`, and compares up to three notes against the actual request. For a question with several parts, it checks what each passage supports.

`search QUERY --explain` shows the evidence behind matches and counts of filtered records. Use `resume ID --focus "late arrivals"` when the mission title is too broad. You can [hide one result for one query and undo it](references/cli.md#hiding-a-mismatch).

When you record a failure, the skill suggests a way to check what went wrong. When you finish, it pairs the failure with later evidence. You can review the proposal, correct it or set it aside. Only proposals you explicitly approve with evidence can return as rules in another mission.

```text
$will-of-fire Review the last failed attempt. What do we know, what are
we still guessing, and what test could settle it? Leave any rule pending.
```

<details>
<summary>Search modes, local vectors and reproducible benchmarks</summary>

`search` defaults to `hybrid`, combining keywords, a multilingual glossary and local vectors when installed. Select `--mode keyword`, `concept`, `semantic` (vectors with a glossary fallback) or `dense` (vectors required) to isolate one method. Use `--mode broad` for the earlier, more permissive hybrid search.

The optional model setup downloads weights and Python packages once. Use Python 3.10+ with pip and adjust the path if installed under `~/.codex/skills`. Ordinary searches run locally. Set `WILL_OF_FIRE_LITE=1` to disable vectors.

```sh
python3 -I -B "$HOME/.agents/skills/will-of-fire/scripts/setup_model.py" --install
python3 "$FIRE" index
```

Indexing is optional. Compare the current and previous search on [five benchmark suites](references/benchmark.md) with or without a model. The summary separates the original 104 questions from 72 new ones. They use synthetic examples in memory and never open your project.

```sh
python3 "$FIRE" benchmark --suite all
python3 "$FIRE" --json benchmark --suite engineering
```

See the [CLI guide](references/cli.md) for `reflect`, `rules`, `review` and how to revoke an approval.

</details>

## Install

[**Download Will of Fire (ZIP)**](https://github.com/Franco-0805/will-of-fire/archive/refs/heads/main.zip) · Python 3.9+ with the standard library. No package downloads or admin rights required.

<details>
<summary>Or paste this into Codex</summary>

```text
Review the installer in https://github.com/Franco-0805/will-of-fire and install it with python3 install.py --all if safe. Preserve existing instructions and leave project memory off until I request it.
```

</details>

1. Extract the ZIP from a trusted source. If you previously cloned the skill directly into a skills folder, move that copy outside the folder first. Setup refuses to overwrite a manual or locally edited install.
2. Double-click **Install.command** on macOS or **Install.cmd** on Windows. From a terminal in the extracted folder you can also run `python3 install.py` (Windows: `py -3 install.py`).
3. Choose **1** for manual use, **2** for all four features or **3** to pick features. Preview the destination and confirm with `y`. One installation covers English, Japanese and Traditional Chinese.

Open a new Codex chat and type `$will-of-fire`. If needed, restart Codex. To enable local records, ask once in each trusted project.

```text
$will-of-fire Initialize local memory for this project.
```

Automation adds guidance for Codex to follow during work. It runs no background service and captures no chat transcripts. Records are plaintext. You can still request any [CLI operation](references/cli.md) manually.

<details>
<summary>Git install, options, updates and removal</summary>

From a folder outside your skills directory, run the following to select all features without the menu.

```sh
git clone https://github.com/Franco-0805/will-of-fire.git will-of-fire-source
cd will-of-fire-source
python3 install.py --all
```

Pass the following options to `python3 install.py`. Each run replaces the previous selection. Combine the individual switches as needed.

| Option | Behavior |
| --- | --- |
| `--basic` | Install the skill without automatic actions |
| `--all` | Enable all four preferences |
| `--auto-start` | Review existing mission context in new project chats |
| `--memory` | Save verified checkpoints and completion notes |
| `--handoff` | Refresh Markdown handoffs, includes memory |
| `--lessons` | Save failed approaches and look up lessons before retrying, includes memory |
| `--all --dry-run` | Preview paths and proposed guidance without writing |
| `--uninstall` | Retire the managed skill and its guidance, preserving project memory |

Rerun setup from the latest download to update. The skill lives at `~/.agents/skills/will-of-fire`. Automation uses a marked section of `$CODEX_HOME/AGENTS.md` (default `~/.codex/AGENTS.md`), or the active nonempty `AGENTS.override.md`. Changed personal instructions and replaced installations are backed up in `~/.agents/will-of-fire-backups/`. Backups may contain private instructions. Keep them local. Use menu option **4** to uninstall.

</details>

---

Independent fan project · [MIT License](LICENSE) for the skill and original documentation. NARUTO and its characters belong to their respective rights holders. The banner and icon are AI-generated fan art.
