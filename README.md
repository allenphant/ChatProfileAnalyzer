<p align="right">
  <a href="#english">English</a> ｜ <a href="#chinese">中文</a>
</p>

---

<a id="english"></a>

# ChatProfileAnalyzer

A Discord bot that fetches channel history and uses AI to analyze each member's communication style and social role. Supports scheduled auto-summaries and a toggleable custom persona mode.

Supports three AI backends — switchable via `.env` without changing any code:

| Backend | Model | Cost |
|---------|-------|------|
| **Groq** | llama-3.3-70b-versatile | Free tier available (recommended) |
| **Gemini** | gemini-2.5-flash | Free tier available |
| **Ollama** | llama3.1 (or any local model) | Fully free, requires local hardware |

---

## Commands

### Summary — Natural Language

`!ai總結` uses the AI model to interpret your time expression directly. No special syntax needed.

| Input | Effect |
|-------|--------|
| `!ai總結` | Last 7 days (default) |
| `!ai總結 today` / `今天` | Since midnight today |
| `!ai總結 yesterday` / `昨天` | Yesterday (full day) |
| `!ai總結 this week` / `這週` | Since Monday |
| `!ai總結 last 3 days` / `最近3天` | Last N days |
| `!ai總結 last 12 hours` / `最近12小時` | Last N hours |
| `!ai總結 3/15 08:00 to 3/16 18:30` / `3/15 08:00到3/16 18:30` | Specific date range |

Append any extra instruction after the time expression:
```
!ai總結 最近3天 focus on who argues the most
!ai總結 昨天 限500則 summarize key decisions
```

### Chat — Persona Mode

`!ai<message>` — Chat with the bot. Behavior depends on whether persona mode is active.

| Command | Effect |
|---------|--------|
| `!ai人設開` | Enable persona mode |
| `!ai人設關` | Disable persona mode (default) |

### Scheduled Auto-Summary

Set `AUTO_SUMMARY_CHANNEL_ID` in `.env`. The bot will post a summary in that channel every `AUTO_SUMMARY_INTERVAL_HOURS` hours automatically.

---

## Deployment Cost

### AI API

| Provider | Free Tier | Paid |
|----------|-----------|------|
| **Groq** | 6,000 tokens/min, 500 req/day | ~$0.59/1M tokens |
| **Gemini** | 15 req/min, 1,500 req/day | ~$0.075/1M tokens |
| **Ollama** | Unlimited (local) | Hardware cost only |

### Hosting (24/7)

| Option | Cost | Notes |
|--------|------|-------|
| Your own PC | $0 | Bot stops when PC is off |
| AWS EC2 t2.micro | Free for 12 months (new accounts) | Best starting point |
| AWS EC2 t2.micro (after free tier) | ~$8–9 USD/month | |
| Oracle Cloud Always Free (ARM) | Free forever | Up to 4 cores, 24GB RAM |

> **AWS Free Tier + Groq free tier = $0 total deployment cost**

---

## Setup

### Prerequisites
- Python 3.8+
- Discord Bot Token
- API Key for your chosen AI backend

### Step 1 — Create a Discord Bot

1. Go to [Discord Developer Portal](https://discord.com/developers/applications)
2. Create Application → **Bot** tab → **Reset Token**
3. **Important**: Enable **Message Content Intent** under Privileged Gateway Intents
4. **OAuth2 > URL Generator** → check `bot` + required permissions (`Send Messages`, `Read Message History`) → invite the bot to your server

### Step 2 — Get an API Key

**Groq**: Sign up at [console.groq.com](https://console.groq.com/), create an API key (`gsk_...`)

**Gemini**: Go to [Google AI Studio](https://aistudio.google.com/), create an API key

**Ollama (local)**: Install [Ollama](https://ollama.com/), run `ollama pull llama3.1`

### Step 3 — Install

```bash
python -m venv venv
.\venv\Scripts\activate        # Windows
# source venv/bin/activate     # macOS / Linux

python -m pip install -r requirements.txt
```

### Step 4 — Configure

Copy `.env.example` to `.env` and fill in your values:

```env
DISCORD_TOKEN=your_discord_token
AI_PROVIDER=groq
GROQ_API_KEY=your_groq_api_key
AUTO_SUMMARY_CHANNEL_ID=your_channel_id
```

> **How to get channel ID**: Discord Settings → Advanced → Enable Developer Mode → right-click a channel → Copy Channel ID

### Step 5 — Run

```bash
python unified_bot.py
```

You should see `✅ 登入成功！` in the terminal.

---

## Customizing the Persona

In `unified_bot.py`, find the clearly marked **🎭 人設設定區** section (around line 98):

```python
# Whether persona mode is ON by default (True/False)
PERSONA_ENABLED_DEFAULT = False

# Persona system prompt — edit this to change the bot's personality
PERSONA_SYSTEM_PROMPT = """..."""

# Default prompt when persona is OFF
DEFAULT_SYSTEM_PROMPT = """..."""
```

Toggle at runtime with `!ai人設開` / `!ai人設關`.

---

## 24/7 Cloud Deployment (AWS EC2)

1. Launch an EC2 t2.micro (Ubuntu 22.04 LTS) instance — use Free Tier
2. SSH in: `ssh -i your-key.pem ubuntu@your-ec2-ip`
3. Set up the environment:

```bash
sudo apt update && sudo apt install python3-venv python3-pip -y
mkdir chat-bot && cd chat-bot
python3 -m venv venv && source venv/bin/activate
# upload unified_bot.py, .env, requirements.txt, then:
python -m pip install -r requirements.txt
```

4. Keep the bot running 24/7 with tmux:

```bash
tmux new -s bot
source venv/bin/activate
python unified_bot.py
# Press Ctrl+B then D to detach — bot keeps running in background
```

To reconnect: `tmux attach -t bot`

---

## Troubleshooting

| Issue | Fix |
|-------|-----|
| Bot online but no response | Enable **Message Content Intent** in Developer Portal |
| `ModuleNotFoundError` after install | Use `.\venv\Scripts\python.exe -m pip install -r requirements.txt` |
| Scheduled summary not posting | Check `AUTO_SUMMARY_CHANNEL_ID` and bot permissions in that channel |
| Gemini 429 errors | Free tier limit hit (15 req/min) — switch to Groq |

---

<a id="chinese"></a>

# ChatProfileAnalyzer — Discord AI 聊天分析機器人

抓取 Discord 頻道歷史對話，使用 AI 分析每位成員的說話風格與人際角色，支援定時自動總結與可切換的人設模式。

支援三種 AI 後端，透過 `.env` 切換，不需修改程式碼：

| AI 後端 | 模型 | 費用 |
|---------|------|------|
| **Groq** | llama-3.3-70b-versatile | 免費方案可用（推薦） |
| **Gemini** | gemini-2.5-flash | 免費方案可用 |
| **Ollama** | llama3.1（可自選） | 完全免費，需自備硬體 |

---

## 指令

### 總結指令 — 自然語言觸發

`!ai總結` 使用 AI 模型直接解讀你的時間描述，不需要特殊格式。

| 輸入 | 效果 |
|------|------|
| `!ai總結` | 過去 7 天（預設） |
| `!ai總結 今天` | 今天零時到現在 |
| `!ai總結 昨天` | 昨天全天 |
| `!ai總結 這週` | 本週一到現在 |
| `!ai總結 最近3天` | 最近 N 天 |
| `!ai總結 最近12小時` | 最近 N 小時 |
| `!ai總結 3/15 08:00到3/16 18:30` | 指定日期與時分區間 |

時間後面直接接額外指示：
```
!ai總結 最近3天 請特別注意誰說話最多
!ai總結 昨天 限500則 重點放在有沒有人吵架
```

### 對話指令 — 人設模式

`!ai<問題>` — 與機器人對話，行為取決於人設模式是否開啟。

| 指令 | 效果 |
|------|------|
| `!ai人設開` | 開啟人設模式 |
| `!ai人設關` | 關閉人設模式（預設） |

### 定時自動總結

在 `.env` 設定 `AUTO_SUMMARY_CHANNEL_ID`，機器人會每隔 `AUTO_SUMMARY_INTERVAL_HOURS` 小時自動在指定頻道發送總結報告。

---

## 部署成本

### AI API

| 服務 | 免費方案 | 付費 |
|------|---------|------|
| **Groq** | 每分鐘 6,000 tokens，每天 500 次 | 約 $0.59 / 1M tokens |
| **Gemini** | 每分鐘 15 次，每天 1,500 次 | 約 $0.075 / 1M tokens |
| **Ollama** | 無限制（本地） | 只有硬體電費 |

### 主機（24 小時在線）

| 方案 | 費用 | 備註 |
|------|------|------|
| 自己電腦開著 | $0 | 關機就停 |
| AWS EC2 t2.micro | 免費（前 12 個月） | 新帳號最推薦 |
| AWS EC2 t2.micro（到期後） | 約 $8–9 USD / 月 | |
| Oracle Cloud Always Free | 永久免費 | ARM 最多 4 核心、24GB RAM |

> **AWS 新帳號 + Groq 免費方案 = 部署成本 $0**

---

## 安裝設定

### 前置需求
- Python 3.8+
- Discord Bot Token
- 選用 AI 後端的 API Key

### Step 1：建立 Discord Bot

1. 前往 [Discord Developer Portal](https://discord.com/developers/applications)
2. 建立 Application → **Bot** 頁面 → **Reset Token**
3. **重要**：開啟 **Message Content Intent**（沒開機器人看不到訊息）
4. **OAuth2 > URL Generator** → 勾選 `bot` + 權限（`Send Messages`、`Read Message History`）→ 用連結邀請機器人進伺服器

### Step 2：取得 AI API Key

**Groq**：前往 [console.groq.com](https://console.groq.com/) 註冊，建立 API Key（`gsk_` 開頭）

**Gemini**：前往 [Google AI Studio](https://aistudio.google.com/) 建立 API Key

**Ollama（本地）**：下載 [Ollama](https://ollama.com/)，執行 `ollama pull llama3.1`

### Step 3：安裝

```bash
python -m venv venv
.\venv\Scripts\activate         # Windows
# source venv/bin/activate      # macOS / Linux

python -m pip install -r requirements.txt
```

> 若出現 `ModuleNotFoundError`：改用 `.\venv\Scripts\python.exe -m pip install -r requirements.txt`

### Step 4：設定環境變數

複製 `.env.example` 為 `.env` 並填入：

```env
DISCORD_TOKEN=你的Discord Token
AI_PROVIDER=groq
GROQ_API_KEY=你的Groq API Key
AUTO_SUMMARY_CHANNEL_ID=你要發總結的頻道ID
```

> **取得頻道 ID**：Discord 設定 → 進階 → 開啟開發者模式 → 右鍵頻道 → 複製頻道 ID

### Step 5：啟動

```bash
python unified_bot.py
```

看到 `✅ 登入成功！` 即代表機器人上線。

---

## 自訂人設

在 `unified_bot.py` 找到標示清楚的 **🎭 人設設定區**（約第 98 行）：

```python
# 啟動時是否預設開啟人設模式
PERSONA_ENABLED_DEFAULT = False

# 人設模式的 System Prompt（在這裡改機器人個性）
PERSONA_SYSTEM_PROMPT = """..."""

# 人設關閉時的預設行為
DEFAULT_SYSTEM_PROMPT = """..."""
```

執行中可用 `!ai人設開` / `!ai人設關` 動態切換。

---

## 雲端部署（AWS EC2 24 小時在線）

1. 開 EC2 t2.micro（Ubuntu 22.04 LTS），使用 Free Tier
2. SSH 連入：`ssh -i 你的金鑰.pem ubuntu@你的EC2 IP`
3. 建置環境：

```bash
sudo apt update && sudo apt install python3-venv python3-pip -y
mkdir chat-bot && cd chat-bot
python3 -m venv venv && source venv/bin/activate
# 上傳 unified_bot.py、.env、requirements.txt 後：
python -m pip install -r requirements.txt
```

4. 用 tmux 讓機器人 24 小時背景運行：

```bash
tmux new -s bot
source venv/bin/activate
python unified_bot.py
# 按 Ctrl+B 再按 D 脫離，機器人繼續在背景跑
```

重新連回：`tmux attach -t bot`

---

## 疑難排解

| 問題 | 解法 |
|------|------|
| 打指令沒有反應 | Developer Portal → Bot → **Message Content Intent** 確認已開啟 |
| `ModuleNotFoundError` | 用 `.\venv\Scripts\python.exe -m pip install -r requirements.txt` |
| 定時總結沒發送 | 確認 `AUTO_SUMMARY_CHANNEL_ID` 正確且機器人有頻道權限 |
| Gemini 429 錯誤 | 免費方案速率限制，改用 Groq |

---

## File Structure

| File | Description |
|------|-------------|
| `unified_bot.py` | Main bot — supports all three AI providers |
| `groqbot.py` | Groq standalone version (legacy) |
| `Gemini_API.py` | Gemini standalone version (legacy) |
| `main.py` | Ollama standalone version (original prototype) |
| `.env.example` | Environment variable template |
| `requirements.txt` | Python dependencies |
