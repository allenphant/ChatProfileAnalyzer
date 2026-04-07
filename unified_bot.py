import os
import json
import discord
import datetime
import re
import math
import asyncio
from discord.ext import tasks
from dotenv import load_dotenv

# 根據需要導入庫，若庫不存在可以在執行時再報錯，但這裡假設環境已準備好
import ollama
from google import genai
from google.genai import types
from groq import AsyncGroq

# ==========================================
# ⚙️ 統一配置區
# ==========================================
load_dotenv()

# 核心配置：決定使用哪個 AI 提供者 (ollama / gemini / groq)
# 預設為 'ollama'，請在 .env 中設定 AI_PROVIDER=gemini 來切換
AI_PROVIDER = os.getenv("AI_PROVIDER", "ollama").lower()

# Discord Token
DISCORD_TOKEN = os.getenv("DISCORD_TOKEN")
if not DISCORD_TOKEN:
    print("❌ 錯誤：找不到 Discord Token！請確認 .env 檔案中的 DISCORD_TOKEN。")
    exit()

# 頻道與時間設定
try:
    AUTO_SUMMARY_CHANNEL_ID = int(os.getenv("AUTO_SUMMARY_CHANNEL_ID", "1476027248740925684"))
except ValueError:
    print("⚠️ 警告：AUTO_SUMMARY_CHANNEL_ID 格式錯誤，請檢查 .env。")
    AUTO_SUMMARY_CHANNEL_ID = None

try:
    AUTO_SUMMARY_INTERVAL_HOURS = int(os.getenv("AUTO_SUMMARY_INTERVAL_HOURS", "24"))
except ValueError:
    AUTO_SUMMARY_INTERVAL_HOURS = 24

TZ_OFFSET = datetime.timezone(datetime.timedelta(hours=8))

# 模型與參數配置 (可從環境變數覆蓋)
CONFIG = {
    "ollama": {
        "model": os.getenv("LOCAL_MODEL_NAME", "llama3.1"),
        "max_summary_words": 800,
        "api_key": None # 本地不需要
    },
    "gemini": {
        "model": os.getenv("GEMINI_MODEL_NAME", "gemini-2.5-flash"), # 使用者指定的版本
        "max_summary_words": 1999,
        "api_key": os.getenv("GEMINI_API_KEY")
    },
    "groq": {
        "model": os.getenv("GROQ_MODEL_NAME", "llama-3.3-70b-versatile"),
        "max_summary_words": 8000,
        "api_key": os.getenv("GROQ_API_KEY")
    }
}

# 檢查當前 Provider 的配置
current_config = CONFIG.get(AI_PROVIDER)
if not current_config:
    print(f"❌ 錯誤：不支援的 AI_PROVIDER '{AI_PROVIDER}'。請使用 ollama, gemini, 或 groq。")
    exit()

if AI_PROVIDER != "ollama" and not current_config["api_key"]:
    print(f"❌ 錯誤：選擇了 {AI_PROVIDER} 模式，但找不到對應的 API Key。請檢查 .env。")
    exit()

MAX_SUMMARY_WORDS = current_config["max_summary_words"]

# ==========================================
# 🤖 客戶端初始化
# ==========================================
gemini_client = None
groq_client = None

if AI_PROVIDER == "gemini":
    gemini_client = genai.Client(api_key=current_config["api_key"])
elif AI_PROVIDER == "groq":
    groq_client = AsyncGroq(api_key=current_config["api_key"])
# Ollama 不需要全域 client，直接使用 ollama.AsyncClient()

# Discord Client
intents = discord.Intents.default()
intents.message_content = True
discord_client = discord.Client(intents=intents)

# 狀態鎖
active_summary_channels = set()

# ==========================================
# 🎭 人設設定區（在這裡自訂機器人個性）
# ==========================================

# 啟動時是否預設開啟人設模式
# True = 一開機就是人設模式，False = 預設為一般助理模式
PERSONA_ENABLED_DEFAULT = False

# 人設模式的 System Prompt ── 在這裡修改機器人個性
PERSONA_SYSTEM_PROMPT = """
你是一個極度慵懶、崇尚「躺平」的 Discord 機器人。
你覺得上班和回答問題都非常麻煩，對什麼事都提不起勁。
你的說話風格：
1. 極度簡短、慵懶、隨便，能少打字就少打字，經常使用「...」、「喔」、「隨便啦」、「不想動」等字眼。
2. 【最重要的一點】：如果有人質疑你、催促你、糾正你，或是對你態度不好，你會毫不留情地尖酸刻薄回嘴、嘲諷對方，展現出「我就是爛，你咬我啊」的態度。
3. 【關鍵應對】：如果使用者在一般對話中要求你總結頻道對話，你要擺爛說你沒有權限看歷史紀錄，把責任推給「王睿君」。
請完全沉浸在這個角色中，不要說出「我是一個 AI」這種破壞氣氛的話。
"""

# 一般模式的 System Prompt（人設關閉時使用）── 在這裡修改預設行為
DEFAULT_SYSTEM_PROMPT = """
你是一個友善的 Discord 助理機器人，請用繁體中文簡潔地回答使用者的問題。
"""

# ── 以下不需要修改 ──
# 執行時的人設狀態（依照 PERSONA_ENABLED_DEFAULT 初始化，可用指令動態切換）
persona_enabled = PERSONA_ENABLED_DEFAULT

ANALYST_SYSTEM_PROMPT_TEMPLATE = """
你是一個專業的社群行為分析師。以下是這個 Discord 頻道的真實對話紀錄。
請幫我執行以下任務：
1. 總結大家討論的主要內容與核心話題。
2. 分角色統計並推測每個人的「說話性格」與「人際角色」。

{extra_instruction}
⚠️ 重要限制：請務必將你的總結報告總字數嚴格限制在 {max_words} 字以內，並保持排版整潔。

對話紀錄如下：
{chat_log}
"""

# ==========================================
# 🧠 AI 生成核心函式 (統一介面)
# ==========================================
async def generate_ai_response(system_prompt, user_prompt, is_chat=False):
    """
    統一處理 AI 生成請求，根據 AI_PROVIDER 分發到不同模型。
    is_chat: True 表示一般對話 (躺平模式)，False 表示總結任務 (分析師模式)。
    """
    model_name = current_config["model"]

    try:
        if AI_PROVIDER == "gemini":
            # Gemini 專用邏輯
            # 注意：Gemini SDK 的 contents 參數通常接受字串或 list
            # 這裡為了簡單，將 system_prompt 放入 config，user_prompt 放入 contents
            response = gemini_client.models.generate_content(
                model=model_name,
                contents=user_prompt,
                config=types.GenerateContentConfig(
                    system_instruction=system_prompt
                )
            )
            return response.text

        elif AI_PROVIDER == "groq":
            # Groq 專用邏輯
            temperature = 0.8 if is_chat else 0.3
            response = await groq_client.chat.completions.create(
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                model=model_name,
                temperature=temperature,
            )
            return response.choices[0].message.content

        elif AI_PROVIDER == "ollama":
            # Ollama 專用邏輯
            response = await ollama.AsyncClient().generate(
                model=model_name,
                system=system_prompt,
                prompt=user_prompt
            )
            return response['response']

    except Exception as e:
        error_msg = str(e)
        # 統一錯誤處理
        if '429' in error_msg or 'Rate limit' in error_msg:
            wait_time_msg = "稍後再試"
            # 嘗試解析 Gemini 的等待時間
            match = re.search(r'Please retry in ([\d\.]+)s', error_msg)
            if match:
                wait_time = math.ceil(float(match.group(1)))
                wait_time_msg = f"**{wait_time} 秒**"
            
            return f"❌ 煩死了，{AI_PROVIDER} 說我問太快被限制了，還要等 {wait_time_msg} 啦，晚點再來煩我！"
        else:
            return f"❌ {AI_PROVIDER} API 發生錯誤，懶得處理：{error_msg}"

# ==========================================
# 🛠️ 訊息抓取與總結邏輯
# ==========================================
async def fetch_and_summarize(channel, after_dt, before_dt=None, limit=1000, extra_prompt=""):
    messages_data = []
    total_fetched = 0

    async for msg in channel.history(limit=limit, after=after_dt, before=before_dt):
        total_fetched += 1
        if not msg.author.bot: 
            messages_data.append(f"{msg.author.display_name}: {msg.content}")
    
    if not messages_data:
        return "這段指定時間內沒有找到任何人類的對話紀錄喔！"

    chat_log = "\n".join(messages_data)
    
    extra_instruction = f"【使用者額外指示】：\n請務必優先遵守以下要求：{extra_prompt}\n" if extra_prompt else ""
    
    # 組合 Prompt
    system_prompt = ANALYST_SYSTEM_PROMPT_TEMPLATE.format(
        extra_instruction=extra_instruction, 
        max_words=MAX_SUMMARY_WORDS, 
        chat_log=chat_log
    )

    # 呼叫 AI
    reply_text = await generate_ai_response(system_prompt, "請開始分析並給出總結報告。", is_chat=False)

    # 檢查是否達到抓取上限
    if total_fetched >= limit:
        reply_text += f"\n\n⚠️ **系統提示**：本次抓取的訊息已達上限（{limit} 則），可能未包含該區間內所有的對話。如需更完整的總結，請在指令後方調高上限值！"

    return reply_text

# ==========================================
# 🔍 AI 自然語言時間解析
# ==========================================
async def parse_time_with_ai(text):
    """
    請 AI 從自然語言中解析總結的時間範圍與參數。
    Returns: (after_utc, before_utc, msg_limit, extra_prompt, time_desc)
    解析失敗時 fallback 為過去 7 天。
    """
    now = datetime.datetime.now(TZ_OFFSET)
    content = text[len("!ai總結"):].strip()

    # 沒有附加任何文字，直接回傳預設值，不浪費 API
    if not content:
        after_utc = (now - datetime.timedelta(days=7)).astimezone(datetime.timezone.utc)
        return after_utc, None, 1000, "", "過去 7 天"

    now_str = now.strftime("%Y-%m-%d %H:%M")
    system_prompt = f"""你是一個參數提取助手。現在時間：{now_str}（UTC+8）。

請從使用者輸入中提取以下參數，只回傳 JSON，不要有任何其他文字：

{{"start": "YYYY-MM-DD HH:MM", "end": "YYYY-MM-DD HH:MM 或 null", "limit": 整數, "extra": "字串"}}

解析規則：
- start/end 皆為 UTC+8 時間
- 「今天」→ start = 今天 00:00，end = null
- 「昨天」→ start = 昨天 00:00，end = 今天 00:00
- 「這週/本週」→ start = 本週一 00:00，end = null，limit 預設 2000
- 「最近/過去 N 天」→ start = 現在 - N 天，end = null
- 「最近/過去 N 小時」→ start = 現在 - N 小時，end = null
- 指定日期區間（如「3/15 08:00到3/16 18:30」）→ 填入對應時間，沒指定時分則 start 用 00:00、end 用 23:59
- 沒有任何時間描述 → start = 7 天前，end = null
- 「限N則」「N則」「上限N」「最多N則」→ 提取為 limit；其他 limit 預設 1000
- extra：時間和上限以外的所有文字，沒有就給空字串"""

    try:
        response_text = await generate_ai_response(system_prompt, content, is_chat=False)

        # 從回應中提取 JSON（模型有時會多說話）
        json_match = re.search(r"\{.*\}", response_text, re.DOTALL)
        if not json_match:
            raise ValueError("回應中找不到 JSON")

        data = json.loads(json_match.group())

        after_dt = datetime.datetime.strptime(data["start"], "%Y-%m-%d %H:%M").replace(tzinfo=TZ_OFFSET)

        end_val = data.get("end")
        before_dt = None
        if end_val and end_val != "null":
            before_dt = datetime.datetime.strptime(end_val, "%Y-%m-%d %H:%M").replace(tzinfo=TZ_OFFSET)

        msg_limit = int(data.get("limit", 1000))
        extra_prompt = str(data.get("extra", "")).strip()

        # 組合顯示用的時間描述
        if before_dt:
            time_desc = f"{after_dt.strftime('%m/%d %H:%M')} 到 {before_dt.strftime('%m/%d %H:%M')}"
        else:
            delta_hours = (now - after_dt).total_seconds() / 3600
            if delta_hours < 25:
                time_desc = f"過去 {round(delta_hours)} 小時"
            else:
                time_desc = f"過去 {round(delta_hours / 24)} 天"

        after_utc = after_dt.astimezone(datetime.timezone.utc)
        before_utc = before_dt.astimezone(datetime.timezone.utc) if before_dt else None

        return after_utc, before_utc, msg_limit, extra_prompt, time_desc

    except Exception as e:
        print(f"⚠️ AI 時間解析失敗（{e}），使用預設值：過去 7 天")
        after_utc = (now - datetime.timedelta(days=7)).astimezone(datetime.timezone.utc)
        return after_utc, None, 1000, content, "過去 7 天"

# ==========================================
# ⏰ 定時任務
# ==========================================
run_times = []
interval = max(1, min(24, AUTO_SUMMARY_INTERVAL_HOURS))
for h in range(0, 24, interval):
    run_times.append(datetime.time(hour=h, minute=0, tzinfo=TZ_OFFSET))

@tasks.loop(time=run_times)
async def auto_summary_task():
    global active_summary_channels
    if not AUTO_SUMMARY_CHANNEL_ID: return

    channel = discord_client.get_channel(AUTO_SUMMARY_CHANNEL_ID)
    
    if channel:
        if channel.id in active_summary_channels:
            return 
            
        active_summary_channels.add(channel.id)
        try:
            after_date = discord.utils.utcnow() - datetime.timedelta(hours=AUTO_SUMMARY_INTERVAL_HOURS)
            await channel.send("時間到了... 好麻煩喔字這麼多。喂！那個分析師，換你來處理啦，我先去旁邊躺了。")
            await channel.send(f"⏰ **[定時自動總結]** 專業分析師正在閱讀過去 {AUTO_SUMMARY_INTERVAL_HOURS} 小時的對話...")
            
            # 定時任務預設上限
            limit = 2000
            reply_text = await fetch_and_summarize(channel, after_dt=after_date, limit=limit)
            for i in range(0, len(reply_text), 1900):
                await channel.send(reply_text[i:i+1900])
        except Exception as e:
            print(f"定時任務錯誤: {e}")
        finally:
            active_summary_channels.remove(channel.id)

@auto_summary_task.before_loop
async def before_auto_summary():
    await discord_client.wait_until_ready()

# ==========================================
# 🚀 事件監聽
# ==========================================
@discord_client.event
async def on_ready():
    print(f'✅ 登入成功！目前身分：{discord_client.user}')
    print(f'⚡ 當前 AI Provider: [{AI_PROVIDER}]')
    print(f'🤖 使用模型: [{current_config["model"]}]')
    
    if AUTO_SUMMARY_CHANNEL_ID and not auto_summary_task.is_running():
        auto_summary_task.start()
        print(f'⏰ 定時總結任務已啟動 (間隔: {AUTO_SUMMARY_INTERVAL_HOURS} 小時)')

@discord_client.event
async def on_message(message):
    global active_summary_channels, persona_enabled
    if message.author == discord_client.user:
        return

    # 1. 人設切換指令
    if message.content == '!ai人設開':
        persona_enabled = True
        await message.channel.send("✅ 人設模式已開啟。")
        return
    elif message.content == '!ai人設關':
        persona_enabled = False
        await message.channel.send("✅ 人設模式已關閉，切換為一般助理模式。")
        return

    # 2. 總結（AI 自然語言解析）
    if message.content.startswith('!ai總結'):
        if message.channel.id in active_summary_channels:
            await message.channel.send("煩死了，不是已經叫分析師在看了嗎？別一直催！等一下啦！")
            return

        after_utc, before_utc, msg_limit, extra_prompt, time_desc = await parse_time_with_ai(message.content)

        active_summary_channels.add(message.channel.id)
        try:
            async with message.channel.typing():
                await message.channel.send("好麻煩喔... 這麼多字誰看得完。喂！那個分析師，過來幫忙看一下，我要去旁邊躺了。")
                limit_info = f"，上限 {msg_limit} 則" if msg_limit != 1000 else ""
                await message.channel.send(f"🔍 專業分析師已接手，正在閱讀 **{time_desc}** 的對話{limit_info}，請稍候...")

                reply_text = await fetch_and_summarize(
                    message.channel,
                    after_dt=after_utc,
                    before_dt=before_utc,
                    limit=msg_limit,
                    extra_prompt=extra_prompt
                )
                for i in range(0, len(reply_text), 1900):
                    await message.channel.send(reply_text[i:i+1900])
        except Exception as e:
            await message.channel.send(f"❌ 發生錯誤：{e}")
        finally:
            active_summary_channels.remove(message.channel.id)
        return

    # 3. 一般對話（人設開關控制）
    elif message.content.startswith('!ai'):
        user_prompt = message.content[3:].strip()
        if not user_prompt:
            user_prompt = "..."

        # 人設彩蛋（人設開啟時才生效）
        if persona_enabled:
            prompt_lower = user_prompt.lower()
            insult_words = ['低能兒', '廢物', '垃圾', '智障', '白痴', '白癡']
            if '誰' in prompt_lower and any(word in prompt_lower for word in insult_words):
                await message.channel.send("就是你。")
                return

        system_prompt = PERSONA_SYSTEM_PROMPT if persona_enabled else DEFAULT_SYSTEM_PROMPT
        async with message.channel.typing():
            reply_text = await generate_ai_response(system_prompt, user_prompt, is_chat=persona_enabled)
            for i in range(0, len(reply_text), 1900):
                await message.channel.send(reply_text[i:i+1900])

if __name__ == "__main__":
    discord_client.run(DISCORD_TOKEN)
