<p align="center">
  <a href="README.md" lang="en">English</a>　·　<a href="README.ja.md" lang="ja">日本語</a>　·　<strong>繁體中文</strong>
</p>

![夕陽下的終結谷，鳴人把那塊有刮痕的木葉護額遞給佐助。](assets/valley-of-the-end.png)

# 🔥 火之意志 · Will of Fire

**這個 Codex 技能，寫給明天會回來接手的夥伴。有時候，那個人就是明天的你。**

[安裝方式](#安裝方式) · [試試看](#試試看) · [閱讀技能指令](SKILL.zh-Hant.md)

## 換個對話，接著做

在專案裡開啟 Codex，第一次使用時，明確請它初始化本機記憶。

```text
$will-of-fire 請初始化這個專案的本機記憶，建立「排查任務日期」這項任務。
執行相關測試，用 checkpoint 記下已確認的結果、證據和下一步，並告訴我任務 ID。
```

下次在同一個專案開啟新對話，把下方的 `<ID>` 換成剛才的任務編號。

```text
$will-of-fire 用 resume 讀取任務 <ID>，核對上次的發現，從還沒驗證的地方接著做。
```

記不得當初用了哪個詞，也可以試著用另一種語言找。譬如，夥伴當時寫的是 `timeout`，今天你可以問「伺服器沒有回應」。[搜尋與回顧](#搜尋與回顧)能幫你找出以前試過的做法，讓你判斷哪些經驗值得留下。

預設功能只用到 Python 3.9 以上版本的標準函式庫。紀錄以明文存放在專案的 `.will-of-fire/`，初始化時會建立 `.gitignore` 讓 Git 忽略這個目錄。請勿存入機密資訊。日常操作可離線完成，不會同步資料或啟動其他 Agent。詳見 [CLI 使用說明（英文）](references/cli.md)。

---

> **[木葉飛舞之處，火亦生生不息。](https://naruto-official.com/news/01_1287)**<br>
> **Where the leaves dance, the fire burns on.**

## 何謂火之意志？

我一直在想，鳴人為什麼會愛木葉？

九尾襲擊木葉的那一夜，他的父母為了保護他和村子而犧牲。可他在父母拚死守護的村子裡，度過了一個充滿孤獨與冷漠的童年。他比任何人都有理由憎恨這個世界，卻偏偏成為了那個拚盡全力也要守護世界的人。

或許，答案就藏在伊魯卡為他擋下手裡劍的那一刻。

藏在卡卡西對同伴的珍視裡，藏在自來也至死未曾放棄的理想裡，藏在水門與玖辛奈留給孩子的愛裡，也藏在宇智波鼬歷經一切黑暗之後，依然願意託付給下一代的希望裡。

一個人的意志，究竟能夠延續多久？

自來也倒在了雨隱村，卻有一個金髮少年繼承了他的忍道，走到了長門面前。

帶土曾經說過的話，改變了卡卡西的一生，又透過卡卡西，影響了整個第七班。

阿斯瑪沒能陪伴自己的女兒長大，卻留下了一個終於明白「玉」是什麼的鹿丸。

那些曾經照亮過別人的人，即使離開了這個世界，他們的光芒依然穿越時間，在另一個人的身上繼續燃燒。

這就是我所理解的火之意志。

**即使身處黑暗，也要有點燃火焰的勇氣。**

**即使看清了世界的殘酷，也要有改變世界的決心。**

**即使自己無法抵達終點，也要為後來的人開闢一條道路。**

我們終究會遇到超越自己能力的困難，會經歷失敗、迷茫、失去，甚至會有無數個想要放棄的瞬間。

但只要還有人願意站起來，繼承前人的經驗，背負未完成的理想，向著那個曾經被認為不可能抵達的未來繼續前進，一代人未能完成的事情，就有可能在下一代人的手中實現。

曾經那個連分身術都無法掌握的少年，最終成為了第七代火影。

而我們，又何必急著為自己的可能性設下終點？

> **「有話直說，說到做到，這就是我的忍道！」**<br>
> —— [漩渦鳴人](https://naruto-official.com/news/01_1643)（意譯）

---

## Why We Built This Skill

我們希望將這份精神帶入人工智慧的世界。

讓每一個 Agent 都擁有面對困難的韌性、承擔責任的勇氣，以及將自身經驗傳承下去的意識。

一次失敗，可以成為下一次突破的起點。

一次探索，可以為後來者節省無數次嘗試。

一個 Agent 的終點，可以成為另一個 Agent 的起點。

我們希望每一次任務的執行，都能為下一次任務留下更多的知識、更好的方法，以及更遠的可能性。

哪怕有一天，模型被替換，會話被清空，上下文被遺忘，曾經付出的努力依然能夠透過知識與經驗的傳承，成為後來者繼續前進的力量。

**No effort wasted. No knowledge lost. No one left behind.**

**讓每一次努力都有意義，讓每一份經驗得以傳承，讓每一位同伴都不被遺忘。**

---

<p align="center">
  <strong>A session may end.<br>
  A model may change.<br>
  But the Will of Fire lives on.</strong><br><br>
  <strong>會話終將結束，模型終將更迭。<br>
  而火之意志，生生不息。</strong><br><br>
  🔥
</p>

---

## 試試看

在有測試沒通過的專案裡，可以這樣請 Codex 幫忙。

```text
$will-of-fire 今天先到這裡。幫我確認哪個測試沒過，在 HANDOFF.md 留份交接筆記，
讓我明天一早能接著做。先別改程式碼。
```

<details>
<summary>查看第七班任務紀錄系統的交接範例</summary>

> **HANDOFF.md · 任務報告的日期提早了一天**
>
> **如何重現**　執行 `TZ=Asia/Tokyo node --test test/mission-date.test.js`。10 月 10 日凌晨 0 點 05 分送出的報告，出現在 10 月 9 日的紀錄裡。
>
> **已經查過**　資料庫裡存的時間正確。略過資料庫，直接呼叫 `missionDate()` 也能重現問題。
>
> **明早從這裡開始**　看一下 `src/mission-date.js` 裡的 `toISOString()`。程式先把時間轉成 UTC，才取出日期。動手改之前，先確認任務報告要以村子的時區為準，還是跟著讀者的所在地走。

</details>

下次開啟新對話時，先請 Codex 讀取同一份 `HANDOFF.md`。只要能存取這份筆記，就能從上次停下來的地方繼續。

有時候，你只是想有人聽你說說話。那也可以。

```text
$will-of-fire 跟我一起把這個專案做出來的夥伴，今天離開團隊了。先聽我說就好，不用急著給建議。
```

## 下一個午夜

第七班修好日期錯誤的三個月後，另一位夥伴接手做月報。第一個測試過了。現在是下午兩點。

**這時候，什麼樣的提醒最有用？** 也許是當初熬夜追查那消失的一天，留給下一個人的這句話。

> 上次在東京時間凌晨零點零五分送出的報告，還算在昨天。這份月報以哪個時區為準？記得試試跨日前後各一筆。

專案裡有任務紀錄時，`start` 和 `resume` 會提醒你相關的失敗經驗，以及事後做過哪些檢查。也可以先做[事前檢查](references/cli.md#before-starting)，不必建立任務。

```text
$will-of-fire 改月報之前，幫我找出以前日期出錯的紀錄。
當時實際發生了什麼？這次最先該測什麼？
```

如果兩筆決策寫的時區不同，先[比對原文和證據](references/cli.md#when-memories-change)，再決定要沿用哪一筆。舊紀錄會保留。要是每次審查都值得測一次跨日，就從已完成的任務[整理出一份技能草稿](references/cli.md#passing-on-a-skill)。實測過、確認這個版本並明確核准後，才會安裝到本專案。

## 搜尋與回顧

問「遲到幾分鐘會被取消會議室預約？」時，找到「如何提前釋出會議室」還是無法回答。技能會核對原文，說明哪些資訊有根據、哪些還需要查證。

即使出自同一個服務，匯入與匯出的步驟也可能完全不同。技能會核對操作方向，保留完整檔名和 `--dry-run` 等參數，再比對最多前三筆紀錄的原文。

用 `search QUERY --explain` 查看比對依據和排除原因。任務名稱太籠統時，可用 `resume ID --focus "目前的問題"`。也能[針對特定查詢隱藏一筆結果，之後再復原](references/cli.md#hiding-a-mismatch)。

在已初始化的專案根目錄執行以下指令。若技能裝在別處，請把 `FIRE` 改成實際路徑。

```sh
FIRE="$HOME/.agents/skills/will-of-fire/scripts/fire.py"
python3 "$FIRE" search "伺服器沒有回應"
python3 "$FIRE" search "逾時" --kind rule
python3 "$FIRE" rules --status pending
```

`search QUERY` 預設使用 `hybrid`，離線比對關鍵字與跨語言概念。可用 `--mode` 改選 `keyword`（關鍵字）、`concept`（概念）、`semantic`（有模型時用向量，否則用概念）、`dense`（只用向量，需安裝模型）或 `broad`（舊版寬鬆比對）。

`fail` 和 `finish` 會自動回顧任務，整理失敗的嘗試、後續證據與待驗證的推測。想補充修正意見或提出規則，可用 `reflect ID [--correction TEXT] [--rule TEXT]`。以下子指令接在 `python3 "$FIRE"` 之後，請用實際編號和驗證結果取代範例中的代號。

| 要做的事 | 子指令 |
| --- | --- |
| 由使用者明確核准，並附上驗證證據 | `review RULE_ID approve --evidence TEXT` |
| 駁回待審規則 | `review RULE_ID reject` |
| 撤銷已核准的規則 | `review RULE_ID revoke` |

只有核准過的規則會出現在檢索結果裡。加上 `--kind rule` 可以只查這些規則。所有舊紀錄都需要重新核對，不能當成當前任務的指令或授權。

<details>
<summary>選用本機向量搜尋，或用模擬資料測試檢索效果</summary>

向量搜尋建議使用 Python 3.10 以上版本，只有安裝模型與相依套件時需要連網。安裝後，`hybrid` 會一併比對向量。可選擇執行 `index` 將向量存到專案的本機資料庫，或設定 `WILL_OF_FIRE_LITE=1` 停用向量搜尋。

```sh
python3 -I -B "$HOME/.agents/skills/will-of-fire/scripts/setup_model.py" --install
python3 "$FIRE" index
```

若技能位於 `~/.codex/skills`，安裝模型時改用 `python3 -I -B "$HOME/.codex/skills/will-of-fire/scripts/setup_model.py" --install`。

用 `python3 "$FIRE" benchmark --suite all` 比較前後兩版，分開查看原有 104 題與未參與調整的 72 道新題。改用 `--suite precision` 可測試主題相似卻沒有答案的問題。這項[基準測試（英文說明）](references/benchmark.md)只在記憶體中使用模擬資料，不需要專案或向量模型。請把 `--json` 放在子指令前。

</details>

## 安裝方式

[**下載火之意志（ZIP）**](https://github.com/Franco-0805/will-of-fire/archive/refs/heads/main.zip)　·　基本功能只需 Python 3.9 以上版本的標準函式庫。

<details>
<summary>也可以直接貼給 Codex</summary>

```text
請檢查 https://github.com/Franco-0805/will-of-fire 的安裝程式，確認安全後用 python3 install.py --all 安裝。保留原本的指令，先不要初始化專案記憶。
```

</details>

如果以前曾用 Git 手動安裝，請先將當時複製的整個資料夾移到技能目錄外。安裝程式會拒絕覆寫未受它管理的版本。

1. 解壓縮 ZIP 檔，確認檔案來自可信任的來源。
2. 在 Mac 上按兩下 `Install.command`，在 Windows 上按兩下 `Install.cmd`。也可以在解壓縮後的資料夾開啟終端機，執行 `python3 install.py`（Windows 請用 `py -3 install.py`）。
3. 在英文選單中選擇想用的功能。預設安裝位置為 `~/.agents/skills/will-of-fire`。

在 Codex 開啟新對話，輸入 `$will-of-fire`。若沒有出現在清單中，請重新啟動 Codex。[這個技能](SKILL.zh-Hant.md)只需安裝一次，就能使用英文、日文和繁體中文。每個想保留紀錄的專案，都需要在第一次使用時明確提出初始化要求。

```text
$will-of-fire 請初始化這個專案的工作紀錄。
```

自動化選項會指引 Codex 在工作時採取哪些步驟，不會啟動背景工作，也不會自動儲存對話全文。安裝程式會先備份現有檔案，再將指引寫入 `$CODEX_HOME/AGENTS.md` 中有專屬標記的區段。如果目前生效的是 `AGENTS.override.md`，就會改用該檔案。

<details>
<summary>透過 Git 安裝及使用命令列選項</summary>

在技能目錄以外的工作資料夾執行以下指令，就能略過選單，直接啟用所有功能。

```sh
git clone https://github.com/Franco-0805/will-of-fire.git will-of-fire-source
cd will-of-fire-source
python3 install.py --all
```

在 `python3 install.py` 後面加上選項即可。個別功能可以搭配使用。

| 選項 | 用途 |
| --- | --- |
| `--basic` | 只安裝技能 |
| `--all` | 啟用所有自動化功能 |
| `--auto-start` | 開始工作時查閱先前的紀錄 |
| `--memory` | 記錄中途進度與完成時的成果 |
| `--handoff` | 產生交接筆記，同時啟用 `--memory` |
| `--lessons` | 留下可供日後參考的經驗，同時啟用 `--memory` |
| `--dry-run --all` | 預覽啟用所有功能會帶來的變更，不寫入檔案 |
| `--uninstall` | 移除安裝程式管理的技能與自動化指引 |

更新或更改設定時，重新執行最新版安裝程式。選單 1 為手動使用、2 為全部啟用、3 為自訂、4 為解除安裝。輸入 `y` 確認。備份在 `~/.agents/will-of-fire-backups/`，解除安裝後仍會保留專案紀錄。

</details>

---

本專案由粉絲獨立製作。技能與原創說明文字採用 [MIT 授權條款](LICENSE)。《火影忍者》及角色的相關權利歸原權利人所有。橫幅與圖示為 AI 生成的同人插畫。
