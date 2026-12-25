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

The optional [CLI](references/cli.md) stores plaintext in a Git-ignored `.will-of-fire/` folder. It suggests a grade from D to S, tracks attempts and role assignments, and saves lessons for future searches. It works locally without network calls, background syncing or a built-in agent launcher.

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

## Install

With Git on macOS or Linux, run this once.

```sh
mkdir -p "$HOME/.agents/skills"
git clone https://github.com/Franco-0805/will-of-fire.git "$HOME/.agents/skills/will-of-fire"
```

Open a new Codex chat and type `$will-of-fire`. If it doesn’t appear, restart Codex. The [skill](SKILL.md) follows your language. One installation covers English, Japanese, and Traditional Chinese. The optional local memory CLI uses Python 3.9+ and SQLite from the standard library. No package installation is required.

<details>
<summary>Update the skill with Git</summary>

```sh
git -C "$HOME/.agents/skills/will-of-fire" pull --ff-only
```

</details>

---

Independent fan project · [MIT License](LICENSE) for the skill and original documentation. NARUTO and its characters belong to their respective rights holders. The banner and icon are AI-generated fan art.
