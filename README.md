<p align="center">
  <strong>English</strong>　·　<a href="README.ja.md" lang="ja">日本語</a>　·　<a href="README.zh-Hant.md" lang="zh-Hant">繁體中文</a>
</p>

![Naruto offers Sasuke his scratched Leaf headband at sunset in the Valley of the End.](assets/valley-of-the-end.png)

# Will of Fire

**A Codex skill for the teammate who comes back tomorrow. Sometimes that’s you.**

[Install](#install) · [Try it](#try-it) · [Read the skill](SKILL.md)

## The headband Naruto kept

The first time Sasuke walked away from the Valley of the End, he left his Leaf headband behind. Naruto had put a scratch across the metal.

Years later, the two of them were back in the same valley. Neither could get up. Sasuke still had one question.

> **Sasuke**　“You’ve never attempted to cut me off... No matter what.<br>
> Why do you keep involving yourself with me?!”
>
> **Naruto**　“When I see you take on stuff and get all messed up...<br>
> ...it kinda...hurts.”

*Masashi Kishimoto, NARUTO, vol. 72, ch. 698 · [Sasuke’s question](https://naruto-official.com/en/news/01_1858) · [Naruto’s answer](https://naruto-official.com/en/news/01_1611)*

In [chapter 699](https://narutowiki.org/chapters/naruto-699), Sasuke leaves the village again. Naruto is waiting for him on the way out.

This time, he lets him go. **He hands back the headband.**

All those years, Naruto had kept something he could only give back if they met again.

## Try it

It’s 2 a.m. You’ve spent three hours chasing a bug. You want to close the laptop, but you know how much of tonight you’ll have to repeat in the morning.

Give Codex this prompt in the project you’re working on.

```text
$will-of-fire I need to stop for tonight. Check the failing test and leave
me a note in HANDOFF.md so I can pick this up tomorrow. Don't change the code.
```

Here’s what that note might look like in a fictional Team Seven mission log app.

> **HANDOFF.md · Mission reports dated one day early**
>
> **Reproduce** — Run `TZ=Asia/Tokyo node --test test/mission-date.test.js`. A report filed at 00:05 on October 10 shows up under October 9.
>
> **Already checked** — The saved timestamp is correct. I reproduced the bug by calling `missionDate()` directly, without the database.
>
> **Start here tomorrow** — In `src/mission-date.js`, check the call to `toISOString()`. It converts the time to UTC before we take the date. Confirm whether reports should use the village’s time zone or the reader’s before changing it.

The next morning, you can start with a decision. You already know how to reproduce the bug.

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

Open a new Codex chat and type `$will-of-fire`. If it doesn’t appear, restart Codex. The [skill](SKILL.md) follows your language. One installation covers English, Japanese, and Traditional Chinese. No scripts or dependencies come with the skill.

<details>
<summary>Update the skill with Git</summary>

```sh
git -C "$HOME/.agents/skills/will-of-fire" pull --ff-only
```

</details>

---

Independent fan project · [MIT License](LICENSE) for the skill and original documentation. NARUTO and its characters belong to their respective rights holders. The banner and icon are AI-generated fan art.
