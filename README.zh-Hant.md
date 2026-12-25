<p align="center">
  <a href="README.md" lang="en">English</a>　·　<a href="README.ja.md" lang="ja">日本語</a>　·　<strong>繁體中文</strong>
</p>

![夕陽下的終結谷，鳴人把那塊有刮痕的木葉護額遞給佐助。](assets/valley-of-the-end.png)

# 火之意志

**這個 Codex 技能，寫給明天會回來接手的夥伴。有時候，那個人就是明天的你。**

[安裝方式](#安裝方式) · [試試看](#試試看) · [閱讀技能指令](SKILL.zh-Hant.md)

## 鳴人一直留著的那塊護額

第一次在終結谷交手後，佐助走了，留下木葉的護額。金屬上那道刮痕，是鳴人劃的。

幾年後，兩個人又回到終結谷。這回，他們連站起來的力氣都沒了。佐助還有一件事想問鳴人。

> **佐助**　「你卻從來沒想過要跟我斷絕關係……無論發生什麼事……<br>
> 你為什麼要為我做到這種地步！？」
>
> **鳴人**　「看到你把那些事全扛在身上，搞得自己一團糟……不知道為什麼……連我……也會痛啊。」

*岸本齊史《火影忍者》第 72 集第 698 話。台詞由本專案依照日文原文翻譯。見[佐助的提問](https://naruto-official.com/news/01_1858)與[鳴人的回答](https://naruto-official.com/news/01_1611)。*

到了[第 699 話](https://narutowiki.org/chapters/naruto-699)，佐助又要離開木葉了。鳴人在路上等他。

這一次，鳴人沒攔他。**他把那塊護額還給了佐助。**

那麼多年，鳴人一直留著一樣東西。得等兩個人再見面，才還得回去。

## 試試看

凌晨兩點。你追了三個小時的 bug，想把筆電闔上，又怕明早醒來，光是回想昨晚試過什麼，就得再走一遍冤枉路。

這時候，打開手邊的專案，跟 Codex 說一聲。

```text
$will-of-fire 今天先到這裡。幫我確認哪個測試沒過，在 HANDOFF.md 留份交接筆記，
讓我明天一早能接著做。先別改程式碼。
```

假設你在替第七班寫一套任務紀錄系統，這份筆記可能會長這樣。

> **HANDOFF.md · 任務報告的日期提早了一天**
>
> **如何重現**　執行 `TZ=Asia/Tokyo node --test test/mission-date.test.js`。10 月 10 日凌晨 0 點 05 分送出的報告，出現在 10 月 9 日的紀錄裡。
>
> **已經查過**　資料庫裡存的時間正確。略過資料庫，直接呼叫 `missionDate()` 也能重現問題。
>
> **明早從這裡開始**　看一下 `src/mission-date.js` 裡的 `toISOString()`。程式先把時間轉成 UTC，才取出日期。動手改之前，先確認任務報告要以村子的時區為準，還是跟著讀者的所在地走。

明早打開電腦，你就能直接從「該用哪個時區」開始。今晚這三個小時，不必再走一次。

有時候，你只是想有人聽你說說話。那也可以。

```text
$will-of-fire 跟我一起把這個專案做出來的夥伴，今天離開團隊了。先聽我說就好，不用急著給建議。
```

## 安裝方式

在已安裝 Git 的 macOS 或 Linux 終端機中執行以下指令。

```sh
mkdir -p "$HOME/.agents/skills"
git clone https://github.com/Franco-0805/will-of-fire.git "$HOME/.agents/skills/will-of-fire"
```

在 Codex 開啟新對話，輸入 `$will-of-fire`。若沒有出現在清單中，請重新啟動 Codex。[這個技能](SKILL.zh-Hant.md)只需安裝一次，就能使用英文、日文和繁體中文，並依照你交談的語言回覆。無須執行安裝腳本或加裝其他套件。

<details>
<summary>更新透過 Git 安裝的技能</summary>

```sh
git -C "$HOME/.agents/skills/will-of-fire" pull --ff-only
```

</details>

---

本專案由粉絲獨立製作。技能與原創說明文字採用 [MIT 授權條款](LICENSE)。《火影忍者》及角色的相關權利歸原權利人所有。橫幅與圖示為 AI 生成的同人插畫。
