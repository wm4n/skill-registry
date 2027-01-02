# 遊戲設計實驗室

把「想讓大家合作」拆成可以實作的規則、可以驗算的限制，以及值得真人試玩的問題。適用於數位遊戲、桌遊、工作坊和激勵制度。內含一個專案級 [AI Skill](skills/game-design-lab/SKILL.md) 和不需安裝套件的 Python 3.9+ 命令列工具。

**先看一個實驗。** 在四人桌遊 [潮汐郵局](skills/game-design-lab/references/tide.md) 中，玩家可以記錄翻過的牌。這件事值得做嗎？在相同的 2,520 種牌序和 256 種硬幣序列下，八輪至少猜對五次的機率，隨機猜為 36.33%，按剩餘張數推理為 88.89%。因此有理由保留公開棄牌區。要知道輪替能否讓更多人參與，還得觀察真人。

## 開始使用

可從 `wm4n/skill-registry` 單獨安裝 `game-design-lab`。已加入來源時跳過第一行，若尚未出現新項目，先更新來源。需要 Python 3.9 以上，腳本只用標準函式庫，無須 API 金鑰。

**Claude Code**

```sh
claude plugin marketplace add wm4n/skill-registry
claude plugin install game-design-lab@wm4n-skill-registry
```

安裝後可用 `/game-design-lab:game-design-lab` 指定任務。

**Codex**

```sh
codex plugin marketplace add wm4n/skill-registry
codex plugin add game-design-lab@wm4n-skill-registry
```

**其他支援 SKILL.md 的工具**　將 registry 的 `plugins/game-design-lab/skills/game-design-lab/` 整個資料夾放進該工具的 skills 目錄，保留 `scripts/`、`assets/`、`agents/` 與 `references/`。工具需要能執行本機 Python 才能完成規則檢查。

在 Codex 對話中可用以下請求。

> 用 $game-design-lab 幫 24 人設計一個 30 分鐘的合作活動，不能用手機，有 6 套紙筆，留兩分鐘緩衝。先跑檢查，再說明怎麼驗證安靜的人也有參與。

也可直接從專案根目錄執行。工具只讀輸入，輸出 JSON，不連網、不呼叫 AI。

```sh
LAB=skills/game-design-lab
python3 "$LAB/scripts/lab.py" list --goal 合作
python3 "$LAB/scripts/lab.py" check "$LAB/assets/activity.json"
python3 "$LAB/scripts/tide_study.py"
```

試著把活動範例的時限改為 28 分鐘。下列指令不改原檔，預期回報 `time`、超時 120 秒，結束碼為 1，沒有 AI 評讀問題。

```sh
python3 -c 'import json,sys; p=json.load(sys.stdin); p["session"]["limit_s"]=1680; print(json.dumps(p))' < skills/game-design-lab/assets/activity.json | python3 skills/game-design-lab/scripts/lab.py check -
```

## 審查與改善既有遊戲

> 用 $game-design-lab review 這個遊戲。先找出新手第一次失敗後最容易卡住的地方，列出證據、最小改法和驗證方法，先不要改檔。

> 用 $game-design-lab 改善這個桌遊的座位公平性。保留四人八輪與勝利條件，實作一個候選版，用同一批牌序比較結果。

可從原始碼、遊戲規則、影片或試玩紀錄開始。Skill 會先找可重現的證據，依 [審查流程](skills/game-design-lab/references/review.md) 整理成指標。命令列工具讀取結構化 JSON，無法直接解析影片或整個專案。只想試用時，可跑下列三行。

```sh
python3 skills/game-design-lab/scripts/lab.py mechanics --goal 重試
python3 skills/game-design-lab/scripts/lab.py review skills/game-design-lab/assets/review.json
python3 skills/game-design-lab/scripts/tide_review.py
```

第一行從 [20 張機制卡](skills/game-design-lab/references/mechanics.json) 查詢審查方向。第二行使用合成的重試計時資料。第三行實際枚舉《潮汐郵局》的原版和候選版，檢查各座位能做選擇的次數與改版代價。[查看實驗結果與試玩建議](skills/game-design-lab/references/review.md#潮汐郵局的座位審查)。

## 從接近需求的設計開始

| 起點 | 可先驗算的事 | 仍待試玩的問題 |
| --- | --- | --- |
| [霧港信號塔](skills/game-design-lab/assets/digital.json) | 單人六輪，四分門檻可達，還有 30 秒緩衝 | 拿掉提示能否幫助隔天解新題？ |
| [潮汐郵局](skills/game-design-lab/assets/tabletop.json) | 12 人三桌，三套牌，另以窮舉測試策略 | 輪替角色能否讓每人都提出理由？ |
| [失物招領所](skills/game-design-lab/assets/activity.json) | 24 人六桌，剛好 30 分鐘。若留兩分鐘，每輪縮短一分鐘並同步調整流程 | 靜寫再討論能否保留更多人的點子？ |
| [修補小站](skills/game-design-lab/assets/incentive.json) | 30 人各領兩張 20 元券，最高 1,200 元，用滿預算 | 顯示剩餘篇數會提高合格修訂率嗎？ |

以上均為原創示範，尚無真人試玩資料。先複製範例，替換對象與限制，保留未修改版本作對照。欄位、試玩計數與結束碼見 [輸入規格](skills/game-design-lab/references/contract.md)。

## 研究與判定順序

1. **硬規則**　檢查必要欄位、策略代碼、分組與器材、時間、勝負可達性和最壞支出。失敗時修正並重跑。文字和數字是否一致仍要另核對。
2. **專用測試**　牌堆、資源和角色會改變後續狀態時，另建模型。保留相同輸入下的對照結果。從 [牌堆實驗程式](skills/game-design-lab/scripts/tide_study.py) 看一個例子。
3. **試玩數據**　預先定義對照、成功事件、最低樣本與不良事件上限。可把兩組實測計數交給同一支檢查器。任一組不良事件超標就停止，樣本不足不判成效。
4. **最後評讀**　通過後，依策略問題檢查取捨、漏洞、排除風險和證據能否轉用。工具不會自動送出任何資料。通過檢查只表示可進一步評讀。

[八張策略卡](skills/game-design-lab/references/strategies.json) 涵蓋從體驗回推規則、選擇權、回想練習、資訊分工、分階段討論、結構化回顧、目標進度與外在獎勵。每張分列來源類型、應用方式、外推限制、對照試驗和評讀問題。**外部書目與摘要尚未連線核實**，目前供追查原文和提出假設。專案內已重跑的數學實驗與外部研究分開記錄。

## 擴充與回歸測試

新增策略時，先核對原文，記下研究對象、比較條件、結果與無法外推的情境，再依現有欄位新增策略卡。可計算的部分加入腳本和通過、失敗兩類測試。若新增媒介，請同步更新範例、欄位規格、Skill 路由與測試。

```sh
python3 -m unittest discover -s tests -v
```
