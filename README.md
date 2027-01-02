# skill-registry

Reusable AI agent skills for Claude Code, Codex, and compatible CLI tools.

## Install as a plugin

```bash
claude plugins install wm4n/skill-registry
```

## Add as a marketplace source

```bash
claude plugins marketplace add wm4n/skill-registry
```

## Available Skills

| Skill | Description |
|-------|-------------|
| [`game-design-lab`](plugins/game-design-lab/README.md) | 獨立的 Claude Code 與 Codex plugin，用於遊戲、桌遊、活動與激勵方案的設計、審查及改版驗證。需 Python 3.9 以上，無須 API 金鑰。 |
| `jira-fetch` | Fetch a JIRA issue and output structured markdown. Supports Atlassian Cloud Basic Auth. |
| `learn-from-repo` | Build a team knowledge base from a repo's merged PRs (with linked Jira tickets and GitHub issues) — extracts business logic, architecture decisions, and lessons-learnt into `docs/knowledge/`, with human confirmation before every write. |
| `task-splitter` | 判斷功能需求是否過大並遞迴拆成 right-sized 子任務。用 INVEST + rubric 判大小、vertical slice 拆分、多平台採 contract-first，每個葉任務含 Gherkin 驗收與 artifact 串接契約（DAG），交棒 `writing-plans`。 |
| `self-evolution` | Agent self-improvement loop: learns from user corrections (root-cause → prevention rule), retrospects on detours, proposes new skills when it notices repeated work, and detects habit/inertia. Each lesson is placed by scope (global / tech-stack / repo / personal) and at the strongest enforcement it allows (lint/test/hook → skill step → `.claude/rules/` → always-on `~/.claude/CLAUDE.md` entry), then cited, reviewed, and retired over time. Works in both Claude Code and Codex. |
| `dev-loop` | 自主開發迴圈：在用 GitHub Issues 的專案裡，一輪做完一張票（看現況 → 挑票 → 實作 → 驗收 → 收尾）再接下一輪，直到剩下的都在等人。合併方式（開 PR／自動合併／直接推）、AI 的決策權（技術／製作人）與版本管理由各專案的 `docs/agents/dev-loop.md` 設定；預設開 PR、不自己合併。花錢、帳號憑證、正式環境與第一次公開發佈一律先問負責人。有裝 Matt Pocock skills 就用，沒裝用內建做法。 |
| `mac-disk-cleanup-scan` | macOS 磁碟空間分析（`mac-disk-cleanup` plugin）：唯讀掃描快取、日誌、暫存、垃圾桶、大檔/舊檔、node_modules、npm/pip/gradle/cargo 快取、Docker、Xcode DerivedData/Archives、iOS 備份、Time Machine 本機快照，產生分類 + 大小排序 + 風險徽章 + 可複製清理指令的報告。只掃描、只回報，絕不刪除。 |
| `team-onboarding` | Onboard the bot to a team like a new hire: ingest onboarding material (local folder, pasted text, links, or interactive interview), tier it by severity, and distill it into a global cross-repo profile under `~/.claude/team-profile/` plus an always-on self-check block in `~/.claude/CLAUDE.md`. MUST-NOT rules stay always-on; details are recalled on demand. Never writes before confirmation. |
| `release-manage` | 版本統籌（`pm-bot-skills` plugin，Summer 專用）：Summer 自主規劃版本——版號、亮點、這一版的需求與修正、上架資訊（商店新功能說明、素材／權限／隱私變動、審核備註），自己開始開發、增刪範圍、承諾單做完自己定版（巡檢由 backlog-triage 段 0 與 product-planning 5c 每輪呼叫）；人類在 Discord 說的增刪、先不要定版一律優先，自動上架的 app（狀態區有 iOS／Android 鍵）的送審中、待上線由主機端 store-poller 寫、Summer 只在巡檢看到審核退件時轉修正中，人類說送審／發佈只指路到版本單 `/submit` 核准送審（審核通過自動上架）、不代轉；清單外的 app 送審了、退件、通過由人類回報後寫回。排版本時就開 release-prep 單。分支、版號、tag、Release 由主機端 release-poller 做，這個 skill 不碰。 |

## Usage

After installing, invoke a skill by name:

```
/jira-fetch JIRA-12345
/jira-fetch JIRA-12345 --comments 10
/learn-from-repo
/dev-loop setup
/dev-loop status
/dev-loop #12
```

`learn-from-repo` runs an interactive init on first use in a repo (Jira settings, branch-pattern detection, module list), then learns incrementally from a checkpoint on later runs. Prerequisites: inside a git repo with a GitHub remote, `gh` authenticated, `jq` installed.

`dev-loop` creates `docs/agents/dev-loop.md` on first use in a repo. To keep it running unattended, set a goal: `/goal 用 dev-loop skill 持續推進這個專案，直到能做的票都做完，或剩下的都在等負責人`. `scripts/status.sh` is read-only. Prerequisites: a GitHub remote, `gh` authenticated, `jq` installed.

`self-evolution` is trigger-based: it activates when the user corrects the agent, when a task involved rework, at task end (a silent quick screen), or on `/self-evolution review`. Records live in `~/.claude/evolution/`. Always-on lessons go in a capped block (max 20) at the end of the global `~/.claude/CLAUDE.md`; repo-specific lessons go in the repo's `.claude/rules/lessons/` (existing `AGENTS.md`/`CLAUDE.md` are left untouched) and, where possible, become lint rules or tests. `scripts/evolution.sh check` validates the records, reports `REVIEW_DUE` (over cap, lessons uncited for 60+ days, or missing an enforcement note), and mirrors the block into `~/.codex/AGENTS.md` for Codex. For Codex with a user-level install (skill copied to `~/.claude/skills/self-evolution`), symlink `~/.codex/skills/self-evolution` → `~/.claude/skills/self-evolution`. Global hooks and new-skill proposals only take effect after explicit user approval. Instructions are written in Traditional Chinese.

## Required Environment Variables

| Variable | Description |
|----------|-------------|
| `JIRA_TOKEN` | Atlassian API token |
| `JIRA_EMAIL` | Atlassian account email |
| `JIRA_BASE_URL` | JIRA instance URL, e.g. `https://yourorg.atlassian.net` |

`learn-from-repo` reads Jira credentials from env vars whose **names** you register in the target repo's `docs/knowledge/config.json` during init (defaults suggested: `JIRA_EMAIL` / `JIRA_API_TOKEN`); token values never enter the repo.
