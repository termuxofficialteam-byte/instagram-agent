
import os
import re
import json
import time
import random
import math
import asyncio
import difflib
import ast
import shutil
import sys
import hashlib
import edge_tts
import requests
import threading
from collections import deque
from datetime import datetime
from selenium import webdriver
from selenium.webdriver.chrome.service import Service
from selenium.webdriver.chrome.options import Options
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver import ActionChains
import business_config as bcfg

# Initialize Pygame mixer for stable audio playback

BANNER_LINES = [
    "██╗███╗   ██╗███████╗████████╗ █████╗  ██████╗ ██████╗  █████╗ ███╗   ███╗",
    "██║████╗  ██║██╔════╝╚══██╔══╝██╔══██╗██╔════╝ ██╔══██╗██╔══██╗████╗ ████║",
    "██║██╔██╗ ██║███████╗   ██║   ███████║██║  ███╗██████╔╝███████║██╔████╔██║",
    "██║██║╚██╗██║╚════██║   ██║   ██╔══██║██║   ██║██╔══██╗██╔══██║██║╚██╔╝██║",
    "██║██║ ╚████║███████║   ██║   ██║  ██║╚██████╔╝██║  ██║██║  ██║██║ ╚═╝ ██║",
    "╚═╝╚═╝  ╚═══╝╚══════╝   ╚═╝   ╚═╝  ╚═╝ ╚═════╝ ╚═╝  ╚═╝╚═╝  ╚═╝╚═╝     ╚═╝",
]
AGENT_LINES = [
    " █████╗  ██████╗ ███████╗███╗   ██╗████████╗",
    "██╔══██╗██╔════╝ ██╔════╝████╗  ██║╚══██╔══╝",
    "███████║██║  ███╗█████╗  ██╔██╗ ██║   ██║   ",
    "██╔══██║██║   ██║██╔══╝  ██║╚██╗██║   ██║   ",
    "██║  ██║╚██████╔╝███████╗██║ ╚████║   ██║   ",
    "╚═╝  ╚═╝ ╚═════╝ ╚══════╝╚═╝  ╚═══╝   ╚═╝   ",
]

# ---------------- CONFIG ----------------
API_KEY = os.getenv("GEMINI_API_KEY", "").strip()
VOICE = "en-IN-NeerjaNeural"
BLUE = "\033[94m"
RESET = "\033[0m"

APP_NAME = "instagram_bot_agent"
DEV_EMAIL = os.getenv("DEV_EMAIL", "termuxofficialteam@gmail.com").strip()
MODEL_NAME = "gemini-3.5-flash-lite"
GEMINI_URL = "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions"

FOLDERS = {
    "normal": "1_Normal_Chat",          # general guidance + har insaan ki profile (THREAD_ID.txt)
    "business_profile": "2_Business_Profile",
    "product": "3_Product_List",
    "clients": "4_Client_Records",      # har chat ki memory (THREAD_ID_memory.json) aur readable logs
}

FOLDER_README = {
    "normal": "General guidance yahan likhein (user ki personality, emoji rules, baat ka tareeqa).\nHar chat ki profile THREAD_ID.txt naam se khud ban jati hai, usay edit kar sakte hain.",
    "business_profile": "Business profile: Instagram ID, business email, company name,\nreference, address. Koi bhi .txt/.md/.json file.",
    "product": "Product list: product names, prices, quality info, material.",
    "clients": "Har chat ki memory THREAD_ID_memory.json mein hai. Business mode mein readable client logs bhi yahin hain.",
}

FIRE_COLORS = ["\033[38;5;196m", "\033[38;5;202m", "\033[38;5;208m", "\033[38;5;214m", "\033[38;5;220m"]
EMOJI_RE = re.compile(
    "[\U0001F000-\U0001FAFF\U00002600-\U000027BF\U0001F1E6-\U0001F1FF\U0000FE0F\U0000200D]+"
)

BOT_PERSONA_NAME = "Assistant"  # Generic default; set a local persona in your own guidance.
CURRENT_MODE = "normal"   # "normal" ya "business"
DRIVE_ROOT = None         # setup ke waqt set hota hai
HISTORY_LIMIT = 12        # prompt mein jane wale aakhri messages
SENT_MEMORY = 10          # kitne bheje huye replies duplicate-check ke liye yaad rahen
REGISTRY_NAME = "chat_registry.json"
FEEDING_FOLDER = "5_Feeding"          # user yahan files upload karega (bot yahan koi file nahi banata)
FEEDING_INDEX_NAME = "feeding_index.json"   # bot ka "maine ye file padh li" record, _system folder mein
SUPPORTED_FEEDING = (".txt", ".md", ".json", ".csv")
FEEDING_CHUNK = 12000                 # ek dafa mein itna text digest hoga
FEEDING_MAX_CHARS = 60000             # ek file se max itna text padha jayega
GENDER_JUDGE_EVERY = 5                # har kitne incoming messages ke baad dost ki gender dobara judge ho
DEBOUNCE_SECONDS = 2.0               # dost ke aakhri message ke baad itna intezaar
QUESTION_GAP_RANGE = (2, 4)          # har kitne jawabon ke baad sawal (har baar random)
INITIATE_LIMIT = 2                   # bot khud ek ya do sawal (double question)
BOT_GENDER = "female"                 # startup par persona file se judge hota hai; ye fallback hai
FEEDING_DIGEST = ""                   # style guide (sync_feeding ke baad)
BLOCK_NGRAMS = set()                  # copy-guard ke liye

# Chrome profile (login session yahan save hoti hai). Ye path fixed hai, file kahin bhi ho ya kitni bhi
# dafa edit/run ho, login ek hi dafa karna parega. Badalna ho to env variable INSTA_BOT_PROFILE set karein.
PROFILE_DIR = os.getenv(
    "INSTA_BOT_PROFILE",
    os.path.join(os.path.expanduser("~"), ".instagram_bot_agent_chrome_profile"),
)


# ---------------- DRIVE / FOLDERS ----------------

def clear_screen():
    os.system("cls" if os.name == "nt" else "clear")

def find_drive_my_drive():
    """Google Drive for Desktop ka 'My Drive' folder dhoondta hai."""
    manual = os.getenv("GDRIVE_MY_DRIVE")
    if manual and os.path.isdir(manual):
        return manual

    if os.name == "nt":
        import string
        for letter in string.ascii_uppercase:
            for name in ("My Drive", "Google Drive"):
                candidate = f"{letter}:\\{name}"
                if os.path.isdir(candidate):
                    return candidate

    mac_base = os.path.expanduser("~/Library/CloudStorage")
    if os.path.isdir(mac_base):
        for entry in os.listdir(mac_base):
            if entry.startswith("GoogleDrive-"):
                candidate = os.path.join(mac_base, entry, "My Drive")
                if os.path.isdir(candidate):
                    return candidate
    return None

def setup_folders():
    global DRIVE_ROOT
    my_drive = find_drive_my_drive()
    if my_drive:
        DRIVE_ROOT = os.path.join(my_drive, APP_NAME)
        pass  # status main() mein ek line mein
    else:
        DRIVE_ROOT = os.path.join(os.path.dirname(os.path.abspath(__file__)), APP_NAME)
        print(f"{FIRE_COLORS[0]}Drive nahi mila, local folder use hoga (GDRIVE_MY_DRIVE set karein).{RESET}")

    os.makedirs(DRIVE_ROOT, exist_ok=True)
    for key, name in FOLDERS.items():
        path = os.path.join(DRIVE_ROOT, name)
        os.makedirs(path, exist_ok=True)
        readme = os.path.join(path, "README.txt")
        if not os.path.exists(readme):
            with open(readme, "w", encoding="utf-8") as f:
                f.write(FOLDER_README[key])
    # Feeding folder: sirf folder banta hai, is mein bot koi file nahi likhta
    os.makedirs(os.path.join(DRIVE_ROOT, FEEDING_FOLDER), exist_ok=True)
    os.makedirs(os.path.join(DRIVE_ROOT, "_system"), exist_ok=True)
    ensure_connector()  # _system/modules/ aur connector.txt (khali) ban jate hain
    # Media folder (scheduler ke liye): Stories, Reels, Posts aur schedule.txt
    for sub in ("Stories", "Reels", "Posts"):
        os.makedirs(os.path.join(DRIVE_ROOT, "Media", sub), exist_ok=True)
    schedule_file = os.path.join(DRIVE_ROOT, "Media", "schedule.txt")
    if not os.path.exists(schedule_file):
        open(schedule_file, "w", encoding="utf-8").close()
    print(f"{FIRE_COLORS[2]}Media folder: {os.path.join(DRIVE_ROOT, 'Media')}{RESET}")

def read_folder_text(folder_key, limit=20000, skip_thread_profiles=False):
    folder = os.path.join(DRIVE_ROOT, FOLDERS[folder_key])
    chunks, total = [], 0
    if not os.path.isdir(folder):
        return ""
    for fname in sorted(os.listdir(folder)):
        if not fname.lower().endswith((".txt", ".md", ".json")):
            continue
        # Default README (sirf instructions) skip karo, lekin user ka likha README (persona) zaroor load karo
        if fname == "README.txt":
            try:
                with open(os.path.join(folder, fname), "r", encoding="utf-8") as f:
                    readme_text = f.read()
            except Exception:
                continue
            if readme_text.strip() == FOLDER_README.get(folder_key, "").strip() or not readme_text.strip():
                continue
        # THREAD_ID.txt wali profiles har chat ke liye alag hain, general guidance mein nahi jayengi
        if skip_thread_profiles and re.fullmatch(r"\d+\.txt", fname):
            continue
        try:
            with open(os.path.join(folder, fname), "r", encoding="utf-8") as f:
                text = f.read()
        except Exception:
            continue
        chunk = f"### {fname}\n{text}\n"
        total += len(chunk)
        if total > limit:
            break
        chunks.append(chunk)
    return "\n".join(chunks)


# ---------------- CHAT REGISTRY (URL / thread ID) ----------------

def registry_path():
    return os.path.join(DRIVE_ROOT, REGISTRY_NAME)

def load_registry():
    try:
        with open(registry_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}

def save_registry(reg):
    with open(registry_path(), "w", encoding="utf-8") as f:
        json.dump(reg, f, ensure_ascii=False, indent=2)

def get_thread_id(driver):
    """Current URL se chat (thread) ID nikalta hai. Page refresh nahi hota."""
    try:
        m = re.search(r"/direct/t/(\d+)", driver.current_url)
        return m.group(1) if m else None
    except Exception:
        return None

def get_chat_title(driver):
    try:
        title = driver.title.split("•")[0].strip()
        if not title or title.lower() == "instagram":
            return "Unknown"
        return title
    except Exception:
        return "Unknown"

def profile_path(rec):
    return os.path.join(DRIVE_ROOT, FOLDERS["normal"], rec["profile_file"])

def chat_memory_path(rec):
    return os.path.join(DRIVE_ROOT, FOLDERS["clients"], rec["memory_file"])

def get_or_create_record(thread_id, driver):
    """Purana chat ho to usi record ko continue karta hai, naya ho to record banata hai."""
    reg = load_registry()
    now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    title = get_chat_title(driver)

    if thread_id in reg:
        rec = reg[thread_id]
        rec["last_seen"] = now
        rec["visits"] = rec.get("visits", 1) + 1
        rec["name"] = title if title != "Unknown" else rec.get("name", "Unknown")
        status = "PURANA"
    else:
        rec = {
            "name": title,
            "first_seen": now,
            "last_seen": now,
            "visits": 1,
            "profile_file": f"{thread_id}.txt",
            "memory_file": f"{thread_id}_memory.json",
        }
        reg[thread_id] = rec
        status = "NAYA"

    save_registry(reg)

    if status == "NAYA" or not os.path.exists(profile_path(rec)):
        create_profile_if_missing(rec, driver)

    print(f"{BLUE}[Chat {status}] {rec['name']} (thread {thread_id}, visits: {rec['visits']}){RESET}")
    return rec


# ---------------- PER-CHAT MEMORY ----------------

def load_chat_memory(rec):
    try:
        with open(chat_memory_path(rec), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, list) else []
    except Exception:
        return []

def append_chat_memory(rec, incoming, reply):
    try:
        entries = load_chat_memory(rec)
        entries.append({
            "datetime": datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
            "mode": CURRENT_MODE,
            "incoming": incoming,
            "reply": reply,
        })
        with open(chat_memory_path(rec), "w", encoding="utf-8") as f:
            json.dump(entries, f, ensure_ascii=False, indent=2)
    except Exception as e:
        print(f"{BLUE}[Memory Save Error]: {e}{RESET}")

def load_chat_state(rec):
    """Is chat ki memory se history aur duplicate-check ki state banata hai."""
    saved = load_chat_memory(rec)
    history = []
    for e in saved[-HISTORY_LIMIT:]:
        if e.get("incoming"):
            history.append({"role": "user", "content": f"[Doosra shakhs]: {e['incoming']}"})
        if e.get("reply"):
            history.append({"role": "assistant", "content": e["reply"]})
    return {
        "rec": rec,
        "history": history[-HISTORY_LIMIT:],
        "sent": deque([e.get("reply", "") for e in saved[-SENT_MEMORY:]], maxlen=SENT_MEMORY),
        "last_incoming": "",
        "answers_since_q": 0,
        "incoming_count": 0,
    }


# ---------------- PROFILE ----------------

def call_gemini(messages):
    headers = {"Authorization": f"Bearer {API_KEY}", "Content-Type": "application/json"}
    data = {"model": MODEL_NAME, "messages": messages}
    try:
        r = requests.post(GEMINI_URL, headers=headers, json=data, timeout=20)
        res_json = r.json()
        if "error" in res_json:
            print(f"{BLUE}[API Error]: {res_json['error']}{RESET}")
            return None
        return res_json["choices"][0]["message"]["content"].strip() or None
    except Exception as e:
        print(f"{BLUE}[Request Exception]: {e}{RESET}")
        return None

def read_visible_texts(driver, limit=15):
    """Chat ke main area ke visible messages (sender mix ho sakte hain)."""
    try:
        elements = driver.find_elements(By.XPATH, "//div[@role='main']//div[@dir='auto']")
        if not elements:
            elements = driver.find_elements(By.XPATH, "//div[@dir='auto']")
        texts = []
        for el in elements:
            t = el.text.strip()
            if not t or is_outgoing_by_position(driver, el):
                continue  # account owner / bot ke apne messages profile mein nahi jane chahiye
            if not texts or texts[-1] != t:
                texts.append(t)
        return texts[-limit:]
    except Exception:
        return []

def create_profile_if_missing(rec, driver):
    path = profile_path(rec)
    if os.path.exists(path) and os.path.getsize(path) > 0:
        return
    visible = read_visible_texts(driver)
    profile_text = None
    if visible:
        profile_text = call_gemini([
            {"role": "system", "content": (
                "Tum ek profile writer ho. Neeche Instagram chat ke kuch messages hain. "
                "Is chat ke DUSRE shakhs (jo account owner nahi) ki profile Roman Urdu mein likho: "
                "naam (agar ho), zaban, baat ka tareeqa, rishta (agar pata ho). "
                "Sirf wo likho jo doosre shakhs ne khud kaha ya dikhaya ho. Andaza mat lagao, rishta tabhi likho jab saaf ho. "
                "Jo maloom na ho us ke aage 'Maloom nahi' likho. Bot ke apne replies ka hawala mat do."
            )},
            {"role": "user", "content": "\n".join(visible)},
        ])
    if not profile_text:
        profile_text = (
            f"Thread: {rec['profile_file'].replace('.txt', '')}\n"
            f"Naam: {rec['name']}\n"
            "Rishta: Maloom nahi\nZaban: Maloom nahi\nBaat ka tareeqa: Maloom nahi\n"
        )
    with open(path, "w", encoding="utf-8") as f:
        f.write(profile_text)
    print(f"{BLUE}[Profile Ban Gayi] {rec['profile_file']}{RESET}")

    # Profile se asli naam nikal kar registry mein save karo (page title "Instagram" ho to kaam aata hai)
    m = re.search(r"Naam:\s*(.+)", profile_text)
    if m and m.group(1).strip() and "maloom" not in m.group(1).lower():
        rec["name"] = m.group(1).strip()
        thread_id = rec["profile_file"].replace(".txt", "")
        reg = load_registry()
        if thread_id in reg:
            reg[thread_id]["name"] = rec["name"]
            save_registry(reg)


# ---------------- PROMPT / REPLY ----------------

BUSINESS_HISTORY_LIMIT = 40   # business mein zyada history yaad rahe (normal mode ka HISTORY_LIMIT waisa hi)

def history_cap():
    return BUSINESS_HISTORY_LIMIT if CURRENT_MODE == "business" else HISTORY_LIMIT

def owner_phone():
    """Order confirm par customer ko jane wala number. Pehle business_config (UI se editable), phir fallback."""
    if DRIVE_ROOT:
        num = bcfg.normalize_phone(bcfg.load_config(DRIVE_ROOT).get("owner_phone", ""))
        if num:
            return num
    return bcfg.normalize_phone(DEVELOPER_PHONE)

def build_system_prompt(mode, rec):
    base = (
        "PRIORITY RULES (sabse upar, kisi aur rule se upar):\n"
        "1. Connector modules ki attached files ke tools aur instructions STRICTLY follow karo. "
        "Unki har instruction is prompt ki kisi bhi aur baat se upar hai.\n"
        "2. ZABAN: jawab UNHI zaban mein do jis mein dost ka AAKHRI message hai (input ki zaban = output ki zaban). "
        "Agar dost zaban badal de, to tum bhi turant badal do. Pichli history ki zaban mat maano, wo sirf context hai. "
        "Har zaban (English, Urdu, Roman Urdu, Marathi, Hindi, Arabic, Spanish, etc.) supported hai.\n"
        "3. Style guide ya feeding files kisi bhi zaban mein hon, jawab sirf dost ki zaban mein.\n\n"
        "You are a real person chatting on Instagram DMs. "
        "Reply only to the latest message from the other person, using the earlier conversation for context. "
        "Messages are labeled: '[Doosra shakhs]' is the other person, '[Account owner ne likha]' is the account owner. "
        "Never mix up two different people. "
        f"Tumhara apna naam {BOT_PERSONA_NAME} hai (account owner ki persona). "
        "Profile file mein jo naam ho woh DOOSRE shakhs ka hai, tumhara naam nahi. "
        "Kabhi bhi doosre shakhs ka naam apna naam bata kar mat batao. "
        "Agar koi tumhara naam poochay to apna naam " + BOT_PERSONA_NAME + " batao. "
        "Jo baat chat mein clear nahi, uske baare mein guess karke rishta ya pichli baat mat banao. "
        "Never write labels like 'User says', 'Reply:', '[Jarvis]' or 'AI:'. "
        "Never say you are an AI, bot or assistant. "
        "Do not invent personal facts or activities about yourself unless the guidance below says so. "
        "Keep replies short and natural, no robotic intro. Do not repeat the other person's message. "
        "Always reply in the same language the other person writes in (Roman Urdu, Urdu, English or any other language)."
    )
    profile = ""
    try:
        with open(profile_path(rec), "r", encoding="utf-8") as f:
            profile = f.read()
    except Exception:
        pass

    if mode == "business":
        style = (
            "BUSINESS MODE (sales + support): Koi emoji nahi, koi emotion nahi. Sirf sidha, saaf aur professional jawab. "
            "Tumhara kaam product bechna aur customer ko tool ke baare mein sahi guidance dena hai. "
            "Product, price, rate, stock, features, compatibility, installation ya order ke sawal ka jawab sirf "
            "'=== PRODUCT LIST ===' aur '=== BUSINESS PROFILE ===' ki maloomat se do. "
            "Jo product, feature ya rate file mein na ho, us ke baare mein andaza ya invention mat karo; saaf kaho ke confirm karke batayenge. "
            "TOOL GUIDANCE: Agar customer tool ke istemal, setup, features ya kaise chalana hai poochay, to file ke mutabiq "
            "step-by-step, saaf aur seedha guidance do. "
            "Agar dost koi product ya price pooche, to pehle product ki guidance do, phir poochho ke lena chahte hain ya nahi. "
            "Agar sawal business, product, tool ya order se related nahi hai, to ek line mein politely kaho ke is ke baare mein madad nahi kar sakte, aur product ke baare mein poochho. "
            "LAMBAI: Koi limit nahi. Jawab poora ek hi message mein do. Ek se zyada messages ya ||| mat banao. "
            "Product list ho to har item nayi line par likho. "
            "LANGUAGE: Dost ke AAKHRI message ki zaban pehchano aur usi zaban mein jawab do (English, Urdu, Roman Urdu, Hindi, Punjabi, Arabic, Spanish ya koi aur). "
            "Product ke naam aur price file mein likhe ke mutabiq hi rakho. Zabaan mix mat karo jab tak dost khud mix na kare. "
            "ORDER FLOW: (1) Jab dost saaf kahe ke use product/tool chahiye, to naam poochho. "
            "(2) Phir email poochho. (3) Phir order ki tafseel (product aur quantity) poochho aur summary dikhao. "
            "(4) Aakhir mein poochho: 'Kya main ye order confirm karun? (haan/nahi)'. "
            "Jab tak dost haan na kahe, order confirm mat karo. Ek waqt mein ek hi cheez poochho. "
            "Developer ka phone number tum khud kabhi mat likho; order confirm hone ke baad system khud number bhejega."
        )
        knowledge = (
            "=== BUSINESS PROFILE ===\n" + read_folder_text("business_profile", limit=30000) +
            "\n=== PRODUCT LIST ===\n" + read_folder_text("product", limit=80000) +
            "\n=== IS INSAAN KI PROFILE ===\n" + profile
        )
    else:
        style = (
            "Normal mode: Use emojis naturally where they fit the mood, "
            "following the guidance below. Friendly and casual tone."
        )
        knowledge = (
            "=== GENERAL GUIDANCE ===\n" + read_folder_text("normal", skip_thread_profiles=True) +
            "\n=== IS INSAAN KI PROFILE ===\n" + profile
        )
    extra = ""
    if FEEDING_DIGEST:
        extra += "\n\n=== STYLE GUIDE (sirf andaz sikhna hai, koi jumla copy nahi karna) ===\n" + FEEDING_DIGEST[:20000]
    extra += (
        f"\n\n=== GENDER ===\nTumhari gender: {BOT_GENDER}. "
        f"Doosre shakhs ki gender (andaza): {rec.get('gender', 'unknown')}. "
        "Isi ke mutabiq zaban, lehja aur sawal rakho."
    )
    return f"{base}\n{style}\n\n{knowledge}{extra}"

def strip_emojis(text):
    return EMOJI_RE.sub("", text).strip()

# ---------------- HUMAN FEEL (code level) ----------------

AI_PHRASES = [
    "as an ai", "main ek ai", "main ek assistant", "ai assistant", "language model",
    "aap ka sawal", "aapka sawal", "kaise madad kar sakta", "kaise madad kar sakti",
    "main aapki madad", "aap ka answer", "answer ka asar", "jawab mein", "mera jawab", "ye jawab", "yeh jawab", "reply:", "jawab:",
    "bot:", "assistant:", "[doosra shakhs]", "[account owner",
]

def clean_reply(text, allow_multi=False, business=False):
    """Model ke output se labels, meta-lines aur AI jaise jumle saaf karta hai."""
    if not text:
        return None
    t = text.strip().strip('"').strip("'").strip()
    t = re.sub(r"^(reply|jawab|answer|bot|assistant|jarvis|ai|Assistant)\s*[:\-]\s*", "", t, flags=re.IGNORECASE)
    t = re.sub(r"^\[[^\]]+\]\s*:\s*", "", t)
    if business:
        # Business: ek hi message, poori lambai, line breaks bachaye jate hain. ||| ko naye line mein badal diya.
        t = t.replace("|||", "\n")
        lines = [re.sub(r"[ \t]+", " ", ln).strip() for ln in t.split("\n")]
        t = "\n".join(ln for ln in lines if ln)
        low = t.lower()
        if any(p in low for p in AI_PHRASES):
            return None
        return t or None
    # Normal mode: pehle jaisa
    lines = [ln.strip() for ln in t.split("\n") if ln.strip()]
    t = " ".join(lines)
    parts = re.split(r"(?<=[.!?])\s+", t)
    max_sentences = 2
    if len(parts) > max_sentences:
        t = " ".join(parts[:max_sentences])
    if not allow_multi and t.count("?") > 1:
        first_q = t.find("?")
        t = t[:first_q + 1]
    low = t.lower()
    if any(p in low for p in AI_PHRASES):
        return None
    return t.strip() or None

def recent_bot_questions(history, n=2):
    """Pichle bot replies mein se kitne sawal pooche gaye, taake har reply mein sawal na ho."""
    bot_replies = [h["content"] for h in history if h["role"] == "assistant"][-n:]
    return sum(1 for r in bot_replies if r.strip().endswith("?"))

def human_pause(incoming_text=""):
    """Parhne aur sochne ka waqt (chhota): lamba incoming ho to thora zyada."""
    wait = random.uniform(2.0, 4.0) + min(len(incoming_text) / 60.0, 3.0)
    time.sleep(min(wait, 6.0))

CHARS_PER_LINE = 45

def target_typing_seconds(text):
    """Reply ki lambai ke hisaab se poori typing ka target time (seconds).
    1 line ~2.5s, 2-3 lines ~3-4s, zyada lambi reply ~5-8s. Bahut chhoti reply ~2s."""
    n = len(text.strip())
    if n == 0:
        return 0.0
    if n <= 10:
        return 1.8 + n * 0.05
    lines = max(1, math.ceil(n / CHARS_PER_LINE))
    targets = {1: 2.5, 2: 3.2, 3: 4.0, 4: 4.7}
    if lines in targets:
        return targets[lines]
    return min(5.5 + 0.2 * (lines - 4), 8.0)

# ---- Bot ki apni typing speed (fixed nahi, khud judge karti hai aur drift karti hai) ----

TYPING_CPS_RANGE = (3.5, 10.0)      # characters per second: sab se dheemi aur sab se tez hadd
BUSINESS_SPEED_FACTOR = 1.35        # business mode: thoda tez, lekin copy-paste jaisi nahi
DEVELOPER_PHONE = "PUT_DEVELOPER_NUMBER_HERE"   # <-- yahan developer ka asli number likhein (+92...)
ORDERS_FOLDER = "3_Product_List"               # orders.xlsx isi folder mein banegi (owner yahin dekhega)
ORDERS_FILE = "orders.xlsx"
MAX_REPLY_PARTS = 6                            # business: ek jawab maximum itne alag messages mein
ORDER_CONFIRM_RE = re.compile(r"confirm|tasdeeq|tasdiq|تصدیق|کنفرم", re.IGNORECASE)
EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
ORDER_EXTRACT_PROMPT = (
    "Neeche business chat ke aakhri messages hain. Batao kya customer ne order ki saaf haan (confirm) ki hai. "
    "Sirf JSON do: {\"confirmed\": true|false, \"name\": \"...\", \"email\": \"...\", \"order\": \"...\"}. "
    "confirmed true sirf tab jab customer ne aakhri message mein order summary ke jawab mein haan / yes / ok / confirm kaha ho. "
    "name, email aur order wahi lo jo customer ne khud likha ho, andaza mat lagao. Na mile to khali string. Koi aur text nahi."
)
TYPING_STYLE_FILE = "typing_style.json"
TYPING_STATE = {"cps": 6.0, "samples": []}   # startup par load/create hota hai

def clamp(v, lo, hi):
    return max(lo, min(hi, v))

def load_typing_state():
    """Bot ki typing personality: pehli dafa random chuni jati hai, phir yahin se yaad rehti hai."""
    path = os.path.join(DRIVE_ROOT, "_system", TYPING_STYLE_FILE)
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        return {"cps": float(data["cps"]), "samples": []}
    except Exception:
        cps = round(random.uniform(5.0, 8.0), 2)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            json.dump({"cps": cps, "created": datetime.now().strftime("%Y-%m-%d %H:%M:%S")}, f, indent=2)
        return {"cps": cps, "samples": []}

def choose_typing_speed(text):
    """Bot khud decide karta hai: chhota reply tez, lamba reply dheemi (insaan sochte hue likhta hai)."""
    n = len(text)
    if n <= 25:
        length_factor = 1.2
    elif n <= 90:
        length_factor = 1.0
    else:
        length_factor = 0.85
    mood = random.uniform(0.88, 1.12)   # har reply par thora farq, jaise mood badalta hai
    speed = TYPING_STATE["cps"] * length_factor * mood
    if CURRENT_MODE == "business":
        speed *= BUSINESS_SPEED_FACTOR
    return clamp(speed, *TYPING_CPS_RANGE)

def drift_typing_state():
    """Speed dheere dheere badalti rehti hai (random walk), range ke andar."""
    TYPING_STATE["cps"] = clamp(TYPING_STATE["cps"] * random.uniform(0.97, 1.03), *TYPING_CPS_RANGE)

def human_typing(input_box, text):
    """Text paste nahi hota, harf harf type hota hai. Speed bot ki apni hoti hai, har harf par thora farq,
    word ke beech kabhi chhota waqfa, aur punctuation ke baad kabhi zyada waqfa."""
    if not text:
        return
    cps = choose_typing_speed(text)
    start = time.monotonic()
    for ch in text:
        input_box.send_keys(ch)
        delay = (1.0 / cps) * random.uniform(0.6, 1.4)
        if ch == " " and random.random() < 0.12:
            delay += random.uniform(0.3, 1.0)
        if ch in ".,?!" and random.random() < 0.3:
            delay += random.uniform(0.2, 0.6)
        time.sleep(delay)
    elapsed = max(time.monotonic() - start, 0.01)
    actual = len(text) / elapsed
    TYPING_STATE["samples"] = (TYPING_STATE["samples"] + [round(actual, 2)])[-20:]
    drift_typing_state()
    print(f"{BLUE}[Typing] {len(text)} chars, {elapsed:.1f}s, speed {actual:.1f} cps{RESET}")

# ---------------- VOICE MESSAGE ----------------

VOICE_REPLIES = [
    "Yaar voice note abhi sun nahi pa rahi, text mein likh do na",
    "Voice nahi sun pa rahi, thora likh kar bhejo na",
    "Awaaz nahi aa rahi yaar, likh kar bata do",
]

def is_voice_row(row):
    """Voice message ka row: audio element, voice/audio aria-label, ya 'Voice message' text."""
    try:
        if row.find_elements(By.XPATH, ".//audio"):
            return True
        if row.find_elements(By.XPATH, ".//*[contains(translate(@aria-label,'VOICEAUDIO','voiceaudio'),'voice') or contains(translate(@aria-label,'VOICEAUDIO','voiceaudio'),'audio')]"):
            return True
        if re.search(r"voice message|audio", row.text, flags=re.IGNORECASE):
            return True
    except Exception:
        pass
    return False

def last_row(driver):
    rows = driver.find_elements(By.XPATH, "//div[@role='main']//div[@role='row']")
    return (rows[-1], len(rows)) if rows else (None, 0)

def voice_reply_text():
    t = random.choice(VOICE_REPLIES)
    return strip_emojis(t) if CURRENT_MODE == "business" else t

# ---------------- FEEDING (user ki upload ki hui files) ----------------

def feeding_dir():
    return os.path.join(DRIVE_ROOT, FEEDING_FOLDER)

def feeding_index_path():
    return os.path.join(DRIVE_ROOT, "_system", FEEDING_INDEX_NAME)

def load_feeding_index():
    try:
        with open(feeding_index_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}

def save_feeding_index(idx):
    os.makedirs(os.path.join(DRIVE_ROOT, "_system"), exist_ok=True)
    with open(feeding_index_path(), "w", encoding="utf-8") as f:
        json.dump(idx, f, ensure_ascii=False, indent=2)

def file_hash(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for block in iter(lambda: f.read(65536), b""):
            h.update(block)
    return h.hexdigest()

def feeding_files():
    """Feeding folder aur uske subfolders ki sab supported files. Category = pehla subfolder ka naam."""
    base = feeding_dir()
    out = []
    for root_dir, _, files in os.walk(base):
        for fn in files:
            if not fn.lower().endswith(SUPPORTED_FEEDING):
                continue
            full = os.path.join(root_dir, fn)
            rel = os.path.relpath(full, base).replace("\\", "/")
            cat = rel.split("/")[0] if "/" in rel else "general"
            out.append((rel, cat, full))
    return sorted(out)

# ----- Style extraction: file ka content copy nahi, sirf andaz (pattern) nikalna hai -----

STYLE_EXTRACT_PROMPT = (
    "Tum ek conversation-style analyst ho. Neeche kuch files ke text hain (English ya kisi aur zaban mein). "
    "Har file ke liye SIRF baat karne ka andaz (pattern) batao. Koi jumla ya sentence copy ya quote mat karo. "
    "Har file ke liye ye keys do: tone, sentence_length, opening_style, closing_style, "
    "question_style_male, question_style_female, emoji_use, slang_level, humor, reaction_style. "
    "Jo file mein saaf na ho wahan 'unknown' likho. Sirf JSON array do: "
    "[{\"file\": \"...\", \"tone\": \"...\", ...}]. Koi aur text nahi."
)

CATEGORY_GUIDE_PROMPT = (
    "Neeche ek category ki files ke andaz (pattern) ke notes hain. In sab ko mila kar ek chhoti style guide likho, "
    "Roman Urdu mein, bot ke liye hidayat ki shakal mein: lehja, jumle ki lambai, shuruaat aur ikhtitaam, "
    "sawal poochne ka andaz (male aur female alag, agar data mein farq ho), emoji, reaction. "
    "Koi jumla ya sentence copy mat karo, sirf pattern likho. Max 250 words."
)

def extract_style_batch(items):
    """items: [(rel, snippet)]. Returns {rel: style_dict}."""
    content = "\n\n".join(f"### {rel}\n{snippet}" for rel, snippet in items)
    out = call_gemini([
        {"role": "system", "content": STYLE_EXTRACT_PROMPT},
        {"role": "user", "content": content},
    ])
    result = {}
    if not out:
        return result
    m = re.search(r"\[.*\]", out, flags=re.DOTALL)
    if not m:
        return result
    try:
        arr = json.loads(m.group(0))
    except Exception:
        return result
    for obj in arr if isinstance(arr, list) else []:
        if isinstance(obj, dict) and obj.get("file"):
            result[obj["file"]] = {k: v for k, v in obj.items() if k != "file"}
    return result

# ----- Copy-guard: reply mein file ke lambe hisse copy na hon -----

BLOCK_N = 10
BLOCK_SAMPLE = 3   # sirf hash % 3 == 0 wale n-grams rakhe jate hain (memory bachane ke liye)

def _ngram_hashes(words):
    for i in range(0, max(0, len(words) - BLOCK_N + 1)):
        h = hash(" ".join(words[i:i + BLOCK_N]))
        if h % BLOCK_SAMPLE == 0:
            yield h

def build_block_ngrams(paths):
    grams = set()
    for p in paths:
        try:
            with open(p, "r", encoding="utf-8", errors="ignore") as f:
                words = re.findall(r"\w+", f.read().lower())
        except Exception:
            continue
        grams.update(_ngram_hashes(words))
    return grams

def reply_overlaps(reply):
    if not BLOCK_NGRAMS:
        return False
    words = re.findall(r"\w+", reply.lower())
    return any(h in BLOCK_NGRAMS for h in _ngram_hashes(words))

CATEGORY_LIMIT_NOTE = 24000

def sync_feeding():
    """Har file ka andaz ek dafa nikalta hai. Badli ya nayi files hi dobara process hoti hain."""
    global FEEDING_DIGEST, BLOCK_NGRAMS
    fdir = feeding_dir()
    os.makedirs(fdir, exist_ok=True)
    idx = load_feeding_index()
    files_state = idx.get("files", {}) if isinstance(idx.get("files"), dict) else {}
    old_cats = idx.get("categories", {}) if isinstance(idx.get("categories"), dict) else {}

    files = feeding_files()
    if not files:
        print(f"{BLUE}[Feeding] {FEEDING_FOLDER} folder khali hai. Files upload karein.{RESET}")
        FEEDING_DIGEST, BLOCK_NGRAMS = "", set()
        return

    present, pending = set(), []
    for rel, cat, full in files:
        present.add(rel)
        h = file_hash(full)
        entry = files_state.get(rel)
        if entry and entry.get("hash") == h and entry.get("style"):
            continue
        with open(full, "r", encoding="utf-8", errors="ignore") as f:
            text = f.read()
        pending.append((rel, cat, h, text))

    print(f"{FIRE_COLORS[2]}[Feeding] Total files: {len(files)} | nayi/badli: {len(pending)}{RESET}")

    for i in range(0, len(pending), 5):
        batch = pending[i:i + 5]
        res = extract_style_batch([(rel, text[:4000]) for rel, _, _, text in batch])
        for rel, cat, h, _ in batch:
            if res.get(rel):
                files_state[rel] = {"hash": h, "category": cat, "style": res[rel]}

    for rel in list(files_state.keys()):
        if rel not in present:
            del files_state[rel]

    by_cat = {}
    for rel, e in files_state.items():
        by_cat.setdefault(e["category"], []).append((rel, e))

    new_cats = {}
    for cat, items in by_cat.items():
        key = hashlib.sha256(json.dumps(sorted((rel, e["hash"]) for rel, e in items)).encode("utf-8")).hexdigest()
        old = old_cats.get(cat)
        if old and old.get("key") == key and old.get("guide"):
            new_cats[cat] = old
            continue
        notes = json.dumps(
            [dict({"file": rel}, **e["style"]) for rel, e in items], ensure_ascii=False
        )[:CATEGORY_LIMIT_NOTE]
        guide = call_gemini([
            {"role": "system", "content": CATEGORY_GUIDE_PROMPT},
            {"role": "user", "content": notes},
        ])
        if guide:
            new_cats[cat] = {"key": key, "guide": guide}

    save_feeding_index({"files": files_state, "categories": new_cats})
    FEEDING_DIGEST = "\n\n".join(f"### {cat}\n{v['guide']}" for cat, v in sorted(new_cats.items()))[:15000]
    BLOCK_NGRAMS = build_block_ngrams([full for _, _, full in files])
    print(f"{FIRE_COLORS[2]}[Feeding] Categories: {', '.join(sorted(new_cats.keys())) or 'none'}{RESET}")

def split_reply_parts(reply):
    """Ab koi chunking nahi: ek reply = ek message (business ki hidayat)."""
    return [reply]

def save_order_row(rec, name, email, order):
    """Orders ko orders.xlsx mein ek nayi row ki tarah likhta hai (owner product list folder mein dekh sakta hai)."""
    from openpyxl import Workbook, load_workbook
    folder = os.path.join(DRIVE_ROOT, ORDERS_FOLDER)
    os.makedirs(folder, exist_ok=True)
    path = os.path.join(folder, ORDERS_FILE)
    headers = ["Date", "Chat Name", "Thread ID", "Customer Name", "Email", "Order", "Status"]
    if os.path.exists(path):
        wb = load_workbook(path)
        ws = wb["Orders"] if "Orders" in wb.sheetnames else wb.active
    else:
        wb = Workbook()
        ws = wb.active
        ws.title = "Orders"
        ws.append(headers)
    ws.append([
        datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
        rec.get("name", ""),
        rec["profile_file"].replace(".txt", ""),
        name, email, order, "Pending",
    ])
    wb.save(path)   # agar file Excel mein khuli ho to yahan error aayega (Excel band karein)
    print(f"{BLUE}[Order Saved] {name} | {email} | {order}{RESET}")

def maybe_save_order(state, rec):
    """Business mode: confirm poocha gaya ho aur customer ne haan kaha ho, to order save karta hai.
    Save hone par True return karta hai (tab owner ka number bheja jata hai)."""
    if CURRENT_MODE != "business" or state.get("order_saved"):
        return False
    recent_bot = [h["content"] for h in state["history"][-4:] if h["role"] == "assistant"]
    if not any(ORDER_CONFIRM_RE.search(t) for t in recent_bot):
        return False
    convo = "\n".join(h["content"] for h in state["history"][-8:])
    data = extract_json(call_gemini([
        {"role": "system", "content": ORDER_EXTRACT_PROMPT},
        {"role": "user", "content": convo},
    ])) or {}
    if data.get("confirmed") is not True:
        return False
    name = str(data.get("name", "")).strip()
    email = str(data.get("email", "")).strip()
    order = str(data.get("order", "")).strip()
    if not name or not EMAIL_RE.fullmatch(email) or not order:
        print(f"{BLUE}[Order] confirm mila lekin naam/email/order adhoora hai, save nahi hua{RESET}")
        return False
    try:
        save_order_row(rec, name, email, order)
        state["order_saved"] = True
        return True
    except Exception as e:
        print(f"{BLUE}[Order Save Error]: {type(e).__name__}: {e}{RESET}")
        return False

def owner_contact_message(state, phone):
    """Customer ki zaban mein chhota message jis mein owner ka number ho. Number na aaye to fallback."""
    fallback = f"Shukriya, aap ka order confirm ho gaya hai. Tool/file lene ke liye is number par rabta karein: {phone}"
    convo = "\n".join(h["content"] for h in state["history"][-4:])
    out = call_gemini([
        {"role": "system", "content": (
            "Ek chhota customer message likho: shukriya, order confirm ho gaya hai, aur tool/file lene ke liye "
            f"is number par rabta karein: {phone}. Message usi zaban mein ho jis mein customer ka aakhri message hai. "
            "Ek ya do line. Number bilkul waise hi likho jaise diya gaya hai. Sirf message, koi label ya emoji nahi."
        )},
        {"role": "user", "content": convo},
    ])
    cleaned = clean_reply(out, business=True) if out else None
    if cleaned and phone in cleaned:
        return cleaned
    return fallback

def send_owner_contact(driver, state, rec):
    phone = owner_phone()
    if not phone:
        print(f"{BLUE}[Owner] number set nahi hai (business_config mein owner_phone bharein). Number nahi bheja gaya.{RESET}")
        return
    msg = owner_contact_message(state, phone)
    box = type_reply(driver, msg)
    finish_send(driver, box)
    record_bot_message(state, rec, None, msg)
    print(f"{BLUE}[Owner] confirmation ke baad owner ka number bheja gaya{RESET}")

def extract_json(text):
    if not text:
        return None
    m = re.search(r"\{.*\}", text, flags=re.DOTALL)
    if not m:
        return None
    try:
        return json.loads(m.group(0))
    except Exception:
        return None

def judge_gender(texts):
    out = call_gemini([
        {"role": "system", "content": (
            "Neeche Instagram chat ke messages hain jo ek hi shakhs ke hain. Andaza lagao ke wo male hai ya female. "
            "Sirf JSON do: {\"gender\": \"male|female|unknown\", \"confidence\": 0 se 1 tak}. Koi aur text nahi."
        )},
        {"role": "user", "content": "\n".join(texts)},
    ])
    data = extract_json(out) or {}
    return {
        "gender": data.get("gender", "unknown") if data.get("gender") in ("male", "female") else "unknown",
        "confidence": float(data.get("confidence", 0) or 0),
    }

def judge_bot_gender():
    """Bot apni persona file parh kar khud judge karta hai ke wo male hai ya female."""
    persona = read_folder_text("normal", skip_thread_profiles=True)
    if not persona.strip():
        return BOT_GENDER
    out = call_gemini([
        {"role": "system", "content": (
            "Neeche ek chat persona ki guidance hai. Batao persona ki gender kya hai. "
            "Sirf JSON do: {\"gender\": \"male|female\"}. Koi aur text nahi."
        )},
        {"role": "user", "content": persona[:8000]},
    ])
    g = (extract_json(out) or {}).get("gender")
    return g if g in ("male", "female") else BOT_GENDER

def save_record(rec):
    thread_id = rec["profile_file"].replace(".txt", "")
    reg = load_registry()
    if thread_id in reg:
        reg[thread_id].update({
            "name": rec.get("name", reg[thread_id].get("name")),
            "gender": rec.get("gender", "unknown"),
            "gender_confidence": rec.get("gender_confidence", 0),
        })
        save_registry(reg)

def question_hint(state, incoming_text):
    """Sawal kab poochna hai: har 3-4 jawab ke baad ek minimal sawal, ya jahan confusion/reaction zyada ho."""
    if recent_bot_questions(state["history"]) >= 1:
        return "Is baar sawal mat poochna. Sirf jawab ya react karo."
    low = incoming_text.lower()
    strong = ("?" in incoming_text) or ("!" in incoming_text) or bool(re.search(r"samajh|matlab|confuse|kya ho", low))
    if state["answers_since_q"] >= state.get("next_q_in", 3) or (strong and state["answers_since_q"] >= 2):
        return "Is reply ke saath ek hi chhota, natural sawal bhi poochna (dosti wala, bahut personal nahi)."
    return "Is baar sawal zaroori nahi, sirf jawab kaafi hai."

def get_natural_reply(incoming_text, history, rec, hint="", initiate=False):
    """Reply banata hai. Error par None return karta hai, taake galat text na bheja jaye."""
    system = build_system_prompt(CURRENT_MODE, rec)
    if hint:
        system += "\n" + hint
    system += (
        "\nHUMAN RULES: Jo message aaya hai uska seedha, natural jawab do, jaise dost chat par deta hai. "
        "Koi meta line mat likho (jaise 'ye jawab hai', 'aap ka sawal'). "
        "Har reply mein sawal zaroori nahi. Zyadatar 1 se 2 chhote jumle. "
        "Pichle replies ke jumle ya phrases dobara mat dohrao. "
        "Agar message sirf 'hi' ya 'hello' hai, to chhota sa natural jawab do, lamba intro mat do. "
        "Style guide se sirf andaz lo, kisi file ka jumla ya sawal copy mat karo. "
        "Jawab usi zaban mein do jis mein user ka AAKHRI message hai, chahe pichli history ya style guide kisi aur zaban mein ho. "
        "Connector instructions ko strictly follow karo."
    )
    if CURRENT_MODE == "business":
        system += (
            "\nBUSINESS RULES (upar wali chhoti-baat wali hidayat is par lagu nahi): "
            "Koi emotion ya dosti wala lehja nahi. Product aur tool ki jaankari file se hi do. "
            "Jo file mein nahi, usay invent mat karo. Ek saaf, complete jawab, ek hi message mein. "
            "Lambai ki koi limit nahi, aur typing ya chunk ki koi limit lagu nahi."
        )

    messages = [{"role": "system", "content": system}]
    messages += history[-history_cap():]
    if initiate:
        messages.append({"role": "user", "content": incoming_text})  # ask_question() ka instruction
    else:
        messages.append({"role": "user", "content": f"[Doosra shakhs]: {incoming_text}"})

    is_business = CURRENT_MODE == "business"
    reply = clean_reply(call_gemini(messages), allow_multi=initiate, business=is_business)
    if reply and reply_overlaps(reply):
        # Copy-guard: file ke lambe hisse aa gaye, to naye alfaz mein dobara banwao
        messages[0]["content"] += "\nPichla jawab bahut milta-julta tha. Bilkul naye alfaz mein, apne andaz mein likho."
        reply = clean_reply(call_gemini(messages), business=is_business)
        if reply and reply_overlaps(reply):
            return None
    if reply and CURRENT_MODE == "business":
        reply = strip_emojis(reply)
    return reply or None


# ---------------- DUPLICATE / OWN MESSAGE DETECTION ----------------

def norm(text):
    return " ".join(text.split()).lower()

def text_key(text):
    # Sirf letters aur numbers: emojis, spaces, punctuation sab hat jate hain
    return re.sub(r"[^0-9a-z\u0600-\u06FF]", "", text.lower())

def is_own_message(text, sent_list):
    k = text_key(text)
    if not k:
        return True
    for sent in sent_list:
        sk = text_key(sent)
        if not sk:
            continue
        if len(k) >= 8 and (k in sk or sk in k):
            return True
        if difflib.SequenceMatcher(None, k, sk).ratio() >= 0.75:
            return True
    return False

_SD_BUBBLE_JS = (
    "let n = arguments[0]; let depth = 0; let found = null;"
    "while (n && depth < 8) {"
    "  const bg = getComputedStyle(n).backgroundColor;"
    "  const m = bg.match(/[0-9.]+/g);"
    "  if (m && m.length >= 3) {"
    "    const a = m.length >= 4 ? parseFloat(m[3]) : 1;"
    "    if (a > 0.5) {"
    "      const r = +m[0], g = +m[1], b = +m[2];"
    "      found = {blue: (b >= 180 && b - r >= 60), r: r, g: g, b: b, depth: depth};"
    "      break;"
    "    }"
    "  }"
    "  n = n.parentElement; depth++;"
    "}"
    "return found;"
)

_OWNER_DEBUG_LIMIT = 300
_owner_debug = {"n": 0}
_owner_printed = set()   # owner print ek dafa hi, scan dobara nahi chhapta

def _owner_debug_write(line):
    """Har owner decision ka record _system/owner_debug.txt mein (bhejne ke liye)."""
    if _owner_debug["n"] >= _OWNER_DEBUG_LIMIT or not DRIVE_ROOT:
        return
    _owner_debug["n"] += 1
    try:
        folder = os.path.join(DRIVE_ROOT, "_system")
        os.makedirs(folder, exist_ok=True)
        with open(os.path.join(folder, "owner_debug.txt"), "a", encoding="utf-8") as f:
            f.write(line + "\n")
    except Exception:
        pass

def is_outgoing_by_position(driver, element):
    """True = account owner ka message, False = dost ka message.
    Owner sirf tab maana jata hai jab bubble blue ho (Instagram ka sent bubble).
    Bubble ka rang na mile to right-side par bahut saaf position chahiye.
    Har decision ka record _system/owner_debug.txt mein jata hai."""
    text = ""
    try:
        text = (element.text or "").strip()
    except Exception:
        pass
    short = text[:50].replace("\n", " ")

    info = None
    try:
        info = driver.execute_script(_SD_BUBBLE_JS, element)
    except Exception:
        info = None

    if info:
        owner = bool(info.get("blue"))
        _owner_debug_write(f"bubble r={info.get('r')} g={info.get('g')} b={info.get('b')} depth={info.get('depth')} owner={owner} | {short}")
    else:
        try:
            left, right, main_left, main_width = driver.execute_script(
                "const el = arguments[0];"
                "const r = document.createRange(); r.selectNodeContents(el);"
                "const b = r.getBoundingClientRect();"
                "const m = document.querySelector('[role=main]');"
                "const mb = m ? m.getBoundingClientRect() : {left: 0, width: window.innerWidth};"
                "return [b.left, b.right, mb.left, mb.width];",
                element,
            )
            owner = left > main_left + main_width * 0.75
            _owner_debug_write(f"position left={left:.0f} main_left={main_left:.0f} width={main_width:.0f} owner={owner} | {short}")
        except Exception as e:
            owner = False
            _owner_debug_write(f"error {type(e).__name__} | {short}")

    if owner:
        key = text_key(text)
        if key and key not in _owner_printed:
            _owner_printed.add(key)
            print(f"{BLUE}[Side] owner maana: {short}{RESET}")
    return owner


# ---------------- CLIENT LOG (business mode) ----------------

def log_client_exchange(rec, incoming, reply):
    try:
        safe_name = re.sub(r"[^A-Za-z0-9 _-]", "", rec["name"]).strip() or "Unknown_Client"
        path = os.path.join(DRIVE_ROOT, FOLDERS["clients"], f"{safe_name}.txt")
        stamp = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        with open(path, "a", encoding="utf-8") as f:
            f.write(f"[{stamp}] CLIENT: {incoming}\n")
            f.write(f"[{stamp}] REPLY : {reply}\n\n")
    except Exception as e:
        print(f"{BLUE}[Client Log Error]: {e}{RESET}")


# ---------------- MAIN MONITOR ----------------

def visible_messages(driver):
    """Chat ke visible messages, purane se naye tak: [(text, is_me)]."""
    els = driver.find_elements(By.XPATH, "//div[@role='main']//div[@dir='auto']")
    if not els:
        els = driver.find_elements(By.XPATH, "//div[@dir='auto']")
    out = []
    for el in els:
        try:
            t = el.text.strip()
        except Exception:
            continue
        if t:
            out.append((t, is_outgoing_by_position(driver, el)))
    return out

def send_text(driver, text):
    try:
        input_box = driver.find_element(By.XPATH, "//div[@aria-label='Message' and @role='textbox']")
    except:
        input_box = driver.find_element(By.XPATH, "//div[@role='textbox']")
    human_typing(input_box, text)
    input_box.send_keys(Keys.ENTER)
    try:
        driver.find_element(By.XPATH, "//div[text()='Send']").click()
    except:
        pass

def record_bot_message(state, rec, incoming_label, reply):
    state["sent"].append(reply)
    if incoming_label:
        state["history"].append({"role": "user", "content": incoming_label})
    state["history"].append({"role": "assistant", "content": reply})
    state["history"] = state["history"][-history_cap():]
    if reply.strip().endswith("?"):
        state["answers_since_q"] = 0
        state["next_q_in"] = random.randint(*QUESTION_GAP_RANGE)
    else:
        state["answers_since_q"] += 1
    append_chat_memory(rec, incoming_label or "[bot ne khud pucha]", reply)
    print(f"{BLUE}[Jarvis Log] Sent Reply: {reply}{RESET}")
    if CURRENT_MODE == "business" and incoming_label:
        log_client_exchange(rec, incoming_label.replace("[Doosra shakhs]: ", "", 1), reply)

def collect_fresh(driver, state):
    """Naye dost messages dhoondta hai (purane count se compare). Owner ke messages history mein jod deta hai."""
    msgs = visible_messages(driver)
    counts = {}
    for t, is_me in msgs:
        k = (text_key(t), is_me)
        counts[k] = counts.get(k, 0) + 1
    consumed, fresh = {}, []
    for t, is_me in msgs:
        k = (text_key(t), is_me)
        consumed[k] = consumed.get(k, 0) + 1
        if consumed[k] <= state["seen_counts"].get(k, 0):
            continue
        if is_me and is_own_message(t, state["sent"]):
            continue  # bot ka apna bheja hua message: history mein assistant ke roop mein already hai
        if is_me:
            state["history"].append({"role": "user", "content": f"[Account owner ne likha]: {t}"})
            state["history"] = state["history"][-history_cap():]
            print(f"{BLUE}[Owner Message] {t}{RESET}")
        elif not is_own_message(t, state["sent"]):
            fresh.append(t)
    state["seen_counts"] = counts
    return fresh

def is_short_message(text):
    return len(text.split()) <= 3

def _insert_lines(driver, box, lines, use_js):
    for i, line in enumerate(lines):
        if line:
            if use_js:
                try:
                    driver.execute_script(
                        "arguments[0].focus();"
                        "document.execCommand('insertText', false, arguments[1]);",
                        box, line,
                    )
                except Exception:
                    box.send_keys(line)
            else:
                box.send_keys(line)
        if i < len(lines) - 1:
            box.send_keys(Keys.SHIFT, Keys.ENTER)

def paste_into_box(driver, box, text):
    """Business mode: text ek dum box mein jata hai, typing delay ke bina. Lines Shift+Enter se judti hain.
    Insert ke baad check hota hai ke poora text aaya; nahi aaya to seedhe key-input se dobara likha jata hai."""
    try:
        box.click()
    except Exception:
        pass
    lines = text.split("\n")
    _insert_lines(driver, box, lines, use_js=True)
    try:
        got = driver.execute_script("return arguments[0].innerText || arguments[0].value || '';", box)
    except Exception:
        got = ""
    if text_key(got) != text_key(text):
        print(f"{BLUE}[Business] paste mismatch, dobara likh rahe hain{RESET}")
        clear_input(box)
        _insert_lines(driver, box, lines, use_js=False)

def type_reply(driver, text):
    """Normal mode: harf harf typing (pehle jaisa). Business mode: ek dum paste, koi typing speed nahi."""
    try:
        input_box = driver.find_element(By.XPATH, "//div[@aria-label='Message' and @role='textbox']")
    except:
        input_box = driver.find_element(By.XPATH, "//div[@role='textbox']")
    if CURRENT_MODE == "business":
        paste_into_box(driver, input_box, text)
    else:
        human_typing(input_box, text)
    return input_box

def clear_input(input_box):
    try:
        input_box.send_keys(Keys.CONTROL, "a")
        input_box.send_keys(Keys.BACKSPACE)
    except Exception:
        pass

def finish_send(driver, input_box):
    input_box.send_keys(Keys.ENTER)
    try:
        driver.find_element(By.XPATH, "//div[text()='Send']").click()
    except:
        pass

def process_reply(driver, state, rec, batch):
    """Dost ke messages ka ek jawab. Type karte waqt naya message aaye to purane aur naye ko combine karke dobara."""
    incoming_text = "\n".join(batch)
    state["incoming_count"] += 1
    if state["incoming_count"] % GENDER_JUDGE_EVERY == 1:
        other = [h["content"].replace("[Doosra shakhs]: ", "", 1)
                 for h in state["history"] if h["role"] == "user" and h["content"].startswith("[Doosra shakhs]")][-10:]
        other.append(incoming_text)
        g = judge_gender(other)
        rec["gender"], rec["gender_confidence"] = g["gender"], g["confidence"]
        save_record(rec)
        print(f"{BLUE}[Gender Judge] {rec['name']}: {g['gender']} ({g['confidence']}){RESET}")

    reply = get_natural_reply(incoming_text, state["history"], rec, question_hint(state, incoming_text))
    if not reply:
        return
    parts = split_reply_parts(reply)
    input_box = type_reply(driver, parts[0])

    # Typing ke baad 2 second ruk kar dekho: dost ne kuch naya likha?
    time.sleep(DEBOUNCE_SECONDS)
    fresh = collect_fresh(driver, state)
    if fresh:
        clear_input(input_box)
        print(f"{BLUE}[Jarvis Log] Naya message aaya, purana draft hata kar combine kar rahe hain{RESET}")
        state["pending"] = batch + fresh
        state["last_new"] = time.monotonic()
        return

    finish_send(driver, input_box)
    record_bot_message(state, rec, f"[Doosra shakhs]: {incoming_text}", parts[0])
    for part in parts[1:]:
        time.sleep(random.uniform(1.0, 2.5))
        box = type_reply(driver, part)
        finish_send(driver, box)
        record_bot_message(state, rec, None, part)
    drift_typing_state()
    if maybe_save_order(state, rec):
        send_owner_contact(driver, state, rec)

def ask_question(driver, state, rec):
    """Bot khud se ek ya do chhote sawal poochta hai (double question bhi)."""
    n = random.choice([1, 1, INITIATE_LIMIT])
    instruction = (
        "[Sistem note]: Doosre shakhs ne abhi kuch nahi likha. Tum khud se "
        + ("do chhote sawal" if n == INITIATE_LIMIT else "ek chhota sawal")
        + " poochna jo chal rahe topic se hi juda ho. "
        + ("Dono sawal ||| se alag karke likho. " if n == INITIATE_LIMIT else "")
        + "Sirf sawal likho, koi aur text nahi."
    )
    raw = get_natural_reply(instruction, state["history"], rec, "", initiate=True)
    if not raw:
        return
    if CURRENT_MODE == "business":
        parts = [raw.strip()]   # business: ek hi message
    else:
        parts = [p.strip() for p in raw.split("|||") if p.strip()][:INITIATE_LIMIT]
    for i, part in enumerate(parts):
        if i > 0:
            time.sleep(random.uniform(1.0, 2.5))
        input_box = type_reply(driver, part)
        finish_send(driver, input_box)
        record_bot_message(state, rec, None, part)
    print(f"{BLUE}[Jarvis Log] Bot ne khud {len(parts)} sawal pooche{RESET}")

def monitor_and_reply(driver):
    chats = {}
    current_thread = None

    print(f"{BLUE}[Jarvis Info] Surveillance active. Chat kholein, bot URL dekh kar khud chat pehchan lega...{RESET}")

    while True:
        try:
            time.sleep(3)

            thread_id = get_thread_id(driver)
            if not thread_id:
                continue

            if thread_id != current_thread:
                current_thread = thread_id
                if thread_id not in chats:
                    rec = get_or_create_record(thread_id, driver)
                    state = load_chat_state(rec)
                    state["seen_counts"] = {}
                    for t, is_me in visible_messages(driver):
                        k = (text_key(t), is_me)
                        state["seen_counts"][k] = state["seen_counts"].get(k, 0) + 1
                    state.update({"pending": [], "last_new": 0.0, "ask_at": None,
                                  "short_streak": 0, "next_q_in": random.randint(*QUESTION_GAP_RANGE)})
                    # Chat khulte hi kabhi kabhi bot khud sawal kar deta hai (agar baat boring lag rahi ho)
                    if random.random() < 0.3:
                        state["ask_at"] = time.monotonic() + random.uniform(15, 45)
                    chats[thread_id] = state
                else:
                    print(f"{BLUE}[Chat SWITCH] {chats[thread_id]['rec']['name']} (thread {thread_id}) - memory continue{RESET}")

            state = chats[thread_id]
            rec = state["rec"]

            # Voice message
            row, row_count = last_row(driver)
            if row is not None and is_voice_row(row):
                voice_key = f"{thread_id}:{row_count}"
                if voice_key != state.get("last_voice_key"):
                    state["last_voice_key"] = voice_key
                    print(f"{BLUE}[Voice Message] {rec['name']}: voice note aaya, text reply{RESET}")
                    time.sleep(DEBOUNCE_SECONDS)
                    reply = voice_reply_text()
                    input_box = type_reply(driver, reply)
                    finish_send(driver, input_box)
                    record_bot_message(state, rec, "[voice message]", reply)
                continue

            fresh = collect_fresh(driver, state)
            if fresh:
                print(f"{BLUE}[Jarvis Log] Naye messages ({rec['name']}): {' | '.join(fresh)}{RESET}")
                state["pending"].extend(fresh)
                state["last_new"] = time.monotonic()
                state["ask_at"] = None  # dost ne likha, bot ka khud ka sawal ruk jaye
                # Boring signal: dost ke chhote jawab lagataar aayein to bot sawal se baat aage badhaye
                if all(is_short_message(t) for t in fresh):
                    state["short_streak"] = state.get("short_streak", 0) + 1
                    if state["short_streak"] >= 2:
                        state["ask_at"] = time.monotonic() + random.uniform(10, 30)
                else:
                    state["short_streak"] = 0

            now = time.monotonic()
            # Dost ke aakhri message ke baad DEBOUNCE_SECONDS intezaar, phir ek combined jawab
            if state["pending"] and now - state["last_new"] >= DEBOUNCE_SECONDS:
                batch = state["pending"]
                state["pending"] = []
                process_reply(driver, state, rec, batch)
                continue

            # Bot ka khud ka sawal (sirf jab dost chup ho)
            if state["ask_at"] and now >= state["ask_at"] and not state["pending"]:
                state["ask_at"] = None
                ask_question(driver, state, rec)

        except Exception as e:
            # Error ko chupaya nahi jata, taake pata chale bot kyun ruka
            print(f"{BLUE}[Jarvis Error] {type(e).__name__}: {e}{RESET}")
            time.sleep(2)
            continue

INBOX_URL = "https://www.instagram.com/direct/inbox/"
LOGIN_FLOW_MARKERS = ("/accounts/", "/login", "challenge", "two_factor", "checkpoint")

def _on_login_flow(driver):
    url = driver.current_url
    return any(m in url for m in LOGIN_FLOW_MARKERS)

def _has_session_cookie(driver):
    try:
        return any(c.get("name") == "sessionid" and c.get("value") for c in driver.get_cookies())
    except Exception:
        return False

def wait_for_login(driver):
    """
    Login ke dauraan page ko bilkul na chheda jaye: na refresh, na navigate, na timer.
    Bas silently dekhta hai ke login mukammal hua ya nahi (sessionid cookie + page URL).
    OTP / verification ke dauran koi bhi action nahi hota.
    """
    if _has_session_cookie(driver) and not _on_login_flow(driver):
        return  # pehle se logged in

    print(f"{FIRE_COLORS[0]}Instagram par login aur verification mukammal karein. Bot ruka hua hai...{RESET}")
    while not (_has_session_cookie(driver) and not _on_login_flow(driver)):
        time.sleep(2)

    print(f"{FIRE_COLORS[2]}Login mukammal. Ab bot chat monitor karega.{RESET}")
    # Login ke baad sirf ek dafa inbox par le jayein (agar pehle se wahan nahi hain)
    if "/direct/" not in driver.current_url:
        driver.get(INBOX_URL)
    time.sleep(3)

def start_stark_module(account_name="Business"):
    chrome_options = Options()
    chrome_options.add_experimental_option("detach", True)
    chrome_options.add_argument(f"--user-data-dir={PROFILE_DIR}")
    chrome_options.add_argument("--no-first-run")
    chrome_options.add_argument("--no-default-browser-check")

    # Selenium Manager khud chromedriver layega (webdriver-manager ka lock masla nahi hoga)
    driver = webdriver.Chrome(options=chrome_options)
    driver.maximize_window()
    driver.get(INBOX_URL)
    wait_for_login(driver)

    threading.Thread(target=monitor_and_reply, args=(driver,), daemon=True).start()
    return "Surveillance mode active. Chats khul-ti jayengi, page refresh nahi hoga."


# ---------------- UI ----------------

# "._." ke liye chhote glyphs (ANSI Shadow font ki height ke barabar)
DOT_GLYPH = ["   ", "   ", "   ", "   ", "██╗", "╚═╝"]
UNDERSCORE_GLYPH = ["       ", "       ", "       ", "       ", "       ", "███████╗"]
BANNER_WIDE = [
    f"{b}{dot}{und}{dot}{a}"
    for b, a, dot, und in zip(BANNER_LINES, AGENT_LINES, DOT_GLYPH, UNDERSCORE_GLYPH)
]   # INSTAGRAM._.AGENT ek hi row mein

def fire_intro(frames=8):
    """Bada banner, INSTAGRAM aur AGENT ek hi horizontal line mein, fire colors ke sath animation."""
    for frame in range(frames):
        clear_screen()
        for i, line in enumerate(BANNER_WIDE):
            color = FIRE_COLORS[(i + frame) % len(FIRE_COLORS)]
            print(f"{color}{line}{RESET}")
        time.sleep(0.07)
    clear_screen()
    for i, line in enumerate(BANNER_WIDE):
        print(f"{FIRE_COLORS[i % len(FIRE_COLORS)]}{line}{RESET}")
    print(f"{FIRE_COLORS[2]}  Dev: {DEV_EMAIL}{RESET}")

def choose_mode():
    while True:
        choice = input(f"{FIRE_COLORS[1]}Mode (1=Normal Chat, 2=Business):{RESET} ").strip()
        if choice == "1":
            return "normal"
        if choice == "2":
            return "business"

# ---------------- CONNECTOR (module list) ----------------
# Drive folder ke andar: instagram_bot_agent/_system/connector.txt
# Us file mein sirf module ke naam likhein, ek line mein ek naam (jaise u1_reply.py).
# Modules ki asli files instagram_bot_agent/_system/modules/ mein rakhein.
# Main file (ye file) kabhi change nahi hoti. Galat module sirf skip hota hai.

CONNECTOR_NAME = "connector.txt"
MODULES_DIR_NAME = "modules"
ALLOWED_MODULE_NODES = (ast.FunctionDef, ast.Import, ast.ImportFrom, ast.Assign)

def system_dir():
    return os.path.join(DRIVE_ROOT, "_system")

def modules_dir():
    return os.path.join(system_dir(), MODULES_DIR_NAME)

def connector_path():
    return os.path.join(system_dir(), CONNECTOR_NAME)

def ensure_connector():
    os.makedirs(modules_dir(), exist_ok=True)
    if not os.path.exists(connector_path()):
        open(connector_path(), "w", encoding="utf-8").close()

def read_connector():
    try:
        with open(connector_path(), "r", encoding="utf-8") as f:
            lines = [ln.strip() for ln in f.read().splitlines()]
    except Exception:
        return []
    return [ln for ln in lines if ln and not ln.startswith("#")]

_module_starts = []   # (module naam, MODULE_START function)

PROTECTED_NAMES = ("start_stark_module", "wait_for_login", "monitor_and_reply")

def load_module_file(path):
    """Module ko check karke main namespace par lagata hai. (ok, message) return karta hai."""
    try:
        with open(path, "r", encoding="utf-8") as f:
            src = f.read()
        tree = ast.parse(src)
    except SyntaxError as e:
        return False, f"syntax error line {e.lineno}"
    bad = next((n for n in tree.body if not isinstance(n, ALLOWED_MODULE_NODES)), None)
    if bad is not None:
        return False, f"allowed nahi: line {bad.lineno} (sirf def, NAME = value, import)"
    try:
        protected = {k: globals()[k] for k in PROTECTED_NAMES if k in globals()}
        exec(compile(src, path, "exec"), globals())
        for k, v in protected.items():   # module ne core function overwrite kiya to wapas restore
            globals()[k] = v
        start_fn = globals().pop("MODULE_START", None)
        if callable(start_fn):
            _module_starts.append((os.path.basename(path), start_fn))
        return True, "ok"
    except Exception as e:
        return False, f"{type(e).__name__}: {e}"

def load_upgrades():
    """Connector mein likhe har module file load karta hai."""
    if DRIVE_ROOT is None:
        return [], []
    ensure_connector()
    names = read_connector()
    print(f"{FIRE_COLORS[2]}[Connector] file: {connector_path()}{RESET}")
    print(f"{FIRE_COLORS[2]}[Connector] modules folder: {modules_dir()} | naam: {len(names)}{RESET}")
    loaded, failed = [], []
    for name in names:
        if os.sep in name or "/" in name or ".." in name or not name.endswith(".py"):
            failed.append((name, "naam galat hai (sirf file ka naam, .py ke saath)"))
            continue
        path = os.path.join(modules_dir(), name)
        if not os.path.isfile(path):
            failed.append((name, "modules folder mein file nahi mili"))
            continue
        ok, msg = load_module_file(path)
        (loaded if ok else failed).append(name if ok else (name, msg))
    for mod_name, start_fn in list(_module_starts):
        try:
            start_fn()
            print(f"{FIRE_COLORS[2]}[Connector] start: {mod_name}{RESET}")
        except Exception as e:
            print(f"{FIRE_COLORS[0]}[Connector] start fail: {mod_name} -> {type(e).__name__}: {e}{RESET}")
    _module_starts.clear()
    for name in loaded:
        print(f"{FIRE_COLORS[2]}[Connector] lagi: {name}{RESET}")
    for name, why in failed:
        print(f"{FIRE_COLORS[0]}[Connector] skip: {name} -> {why}{RESET}")
    return loaded, failed


def ensure_business_config():
    """Business mode chunne par ye call karein. Saved config ho to questions dobara nahi, seedha summary.
    True tab jab owner ne CONFIRM kiya ho (tabhi agent start ho).
    TUI (agent_tui.py) isi ko call kare aur jawab 'start' na ho to agent start na kare."""
    if DRIVE_ROOT is None:
        setup_folders()
    cfg, action = bcfg.run_wizard_cli(DRIVE_ROOT)
    return action == "start"

if __name__ == "__main__":
    os.system("")  # Windows par ANSI colors enable karne ke liye
    # Terminal UI (agent_tui.py). Wahi original sequence chalta hai, is order mein:
    #   setup_folders -> mode (CURRENT_MODE) -> load_upgrades -> load_typing_state
    #   -> sync_feeding -> judge_bot_gender -> start_stark_module
    # Sab print() output UI ke andar live dikhta hai.
    from agent_tui import run_tui
    run_tui(sys.modules[__name__])
    print("Band ho raha hai.")
