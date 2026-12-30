# Media scheduler (browser route, bina API). Schedule file se due media dhoondta hai, caption banata hai,
# aur ek alag tab mein Instagram par upload karta hai. Ye experimental hai: Instagram ka UI badal sakta hai.
# Chat monitor ko pause karne ke liye get_thread_id None deta hai jab upload chal raha ho.
# Ye module connector mein sab se aakhir mein hona chahiye.

from datetime import timedelta, timezone

MEDIA_DIR_NAME = "Media"
MEDIA_FOLDERS = {"STORY": "Stories", "REEL": "Reels", "POST": "Posts"}
MEDIA_PKT = timezone(timedelta(hours=5))
MEDIA_DAILY_CAP = 3
MEDIA_GAP_RANGE = (1800, 5400)     # do uploads ke beech 30 se 90 minute (random)
MEDIA_CHECK_SECONDS = 60
MEDIA_CHAT_QUIET_SECONDS = 30      # chat reply khatam hone ke itni der baad hi upload
MEDIA_LINE_RE = re.compile(
    r"^\s*(?:(\d{4}-\d{2}-\d{2})\s+)?\(?(\d{1,2}:\d{2})\s*(AM|PM)?\)?\s*\(?\s*(STORY|REEL|POST)\s*\)?\s*\(?\s*([^\s()]+)\s*\)?\s*$",
    re.IGNORECASE,
)
MS_CAPTION_PROMPT = (
    "Tum ek Instagram user ho. Is post ke liye ek chhota, insani caption likho. "
    "Rules: 1 se 2 chhote jumle. Koi list nahi. Hashtags zyada se zyada 3, ya bilkul nahi. "
    "Generic lines mat likho (jaise 'aaj ka din'). Jo tasveer mein nazar aaye, usi par raho. "
    "Zaban Roman Urdu ya English, jo natural lage. Sirf caption likho, koi aur text nahi."
)

_MS = {
    "driver": None,
    "started": False,
    "chat_busy": False,
    "last_chat_done": 0.0,
    "uploading": False,
}

_ms_prev_get_thread_id = get_thread_id
_ms_prev_process_reply = process_reply

def get_thread_id(driver):
    if _MS["driver"] is None:
        _MS["driver"] = driver
        _ms_start_thread()
    if _MS["uploading"]:
        return None  # upload ke dauraan chat monitor pause
    return _ms_prev_get_thread_id(driver)

def process_reply(driver, state, rec, batch):
    _MS["chat_busy"] = True
    try:
        return _ms_prev_process_reply(driver, state, rec, batch)
    finally:
        _MS["chat_busy"] = False
        _MS["last_chat_done"] = time.monotonic()

def ensure_media_folders():
    """Media/Stories, Media/Reels, Media/Posts aur schedule.txt (khali) banata hai, agar pehle se nahi hain."""
    if not DRIVE_ROOT:
        return
    for sub in MEDIA_FOLDERS.values():
        os.makedirs(os.path.join(media_root(), sub), exist_ok=True)
    if not os.path.exists(schedule_path()):
        open(schedule_path(), "w", encoding="utf-8").close()

def _ms_start_thread():
    if _MS["started"]:
        return
    _MS["started"] = True
    ensure_media_folders()
    threading.Thread(target=_ms_loop, daemon=True).start()
    print(f"{BLUE}[Media] scheduler chal raha hai (browser route){RESET}")

# ---------- files ----------

def media_root():
    return os.path.join(DRIVE_ROOT, MEDIA_DIR_NAME)

def schedule_path():
    return os.path.join(media_root(), "schedule.txt")

def posted_path():
    return os.path.join(DRIVE_ROOT, "_system", "posted.json")

def load_posted():
    try:
        with open(posted_path(), "r", encoding="utf-8") as f:
            data = json.load(f)
        return data if isinstance(data, dict) else {"items": {}, "next_allowed": 0}
    except Exception:
        return {"items": {}, "next_allowed": 0}

def save_posted(data):
    os.makedirs(os.path.join(DRIVE_ROOT, "_system"), exist_ok=True)
    with open(posted_path(), "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)

def media_file_path(kind, fname):
    p = os.path.join(media_root(), MEDIA_FOLDERS[kind], fname)
    return p if os.path.isfile(p) else None

def notes_for(path):
    stem = os.path.splitext(path)[0]
    try:
        with open(stem + ".txt", "r", encoding="utf-8") as f:
            return f.read().strip()
    except Exception:
        return ""

# ---------- schedule ----------

def ms_parse_schedule(text, now):
    items = []
    for raw in text.splitlines():
        line = raw.strip()
        if not line or line.startswith("#"):
            continue
        m = MEDIA_LINE_RE.match(line)
        if not m:
            continue
        date_s, hm, ampm, kind, fname = m.groups()
        hh, mm = (int(x) for x in hm.split(":"))
        if ampm:
            hh = hh % 12 + (12 if ampm.upper() == "PM" else 0)
        day = datetime.strptime(date_s, "%Y-%m-%d").date() if date_s else now.date()
        due = datetime(day.year, day.month, day.day, hh, mm, tzinfo=MEDIA_PKT)
        key = f"{due.isoformat()}|{kind.upper()}|{fname}" if date_s else f"daily|{kind.upper()}|{fname}"
        items.append({"due": due, "kind": kind.upper(), "file": fname, "key": key})
    return items

def ms_pending(items, posted, now):
    out = []
    for it in items:
        if it["key"] in posted["items"]:
            continue
        if it["due"] > now or it["due"] < now - timedelta(hours=6):
            continue
        if not media_file_path(it["kind"], it["file"]):
            continue
        out.append(it)
    return sorted(out, key=lambda x: x["due"])

def ms_today_count(posted, now):
    today = now.date().isoformat()
    return sum(1 for v in posted["items"].values() if v.get("status") == "ok" and v.get("day") == today)

# ---------- caption ----------

def ms_frame_b64(path):
    """Media ka ek frame (image ya video ka pehla second) base64 mein. Video ke liye ffmpeg chahiye."""
    import base64, subprocess
    ext = os.path.splitext(path)[1].lower()
    if ext in (".jpg", ".jpeg", ".png"):
        with open(path, "rb") as f:
            raw = f.read()
        mime = "image/png" if ext == ".png" else "image/jpeg"
        return mime, base64.b64encode(raw).decode("ascii")
    try:
        out = subprocess.run(
            ["ffmpeg", "-ss", "00:00:01", "-i", path, "-frames:v", "1", "-q:v", "3", "-f", "image2", "pipe:1"],
            capture_output=True, timeout=60,
        )
        if out.returncode == 0 and out.stdout:
            return "image/jpeg", base64.b64encode(out.stdout).decode("ascii")
    except Exception:
        pass
    return None, None

def ms_make_caption(kind, path):
    """Caption: agar notes file hai to notes se, warna video/image ke frame se (AI khud dekh kar likhta hai)."""
    notes = notes_for(path)
    user_parts = [{"type": "text", "text": f"Type: {kind}. File: {os.path.basename(path)}. "
                                          f"Notes: {notes if notes else 'koi notes nahi, sirf image dekh kar likho'}."}]
    if not notes:
        mime, b64 = ms_frame_b64(path)
        if not b64:
            return ""  # frame nahi mila (ffmpeg nahi), caption khali: is ko behtar banane ke liye ffmpeg install karein
        user_parts.append({"type": "image_url", "image_url": {"url": f"data:{mime};base64,{b64}"}})
    text = call_gemini([
        {"role": "system", "content": MS_CAPTION_PROMPT},
        {"role": "user", "content": user_parts},
    ])
    cap = clean_reply(text) or ""
    tags = re.findall(r"#\w+", cap)
    if len(tags) > 3:
        for t in tags[3:]:
            cap = cap.replace(t, "")
    return " ".join(cap.split())

# ---------- browser upload ----------

def _ms_click(driver, xpaths):
    for xp in xpaths:
        try:
            els = driver.find_elements(By.XPATH, xp)
            if els:
                els[0].click()
                return True
        except Exception:
            continue
    raise RuntimeError(f"button nahi mila: {xpaths[0]}")

def _ms_dump(driver):
    try:
        with open(os.path.join(DRIVE_ROOT, "_system", "upload_debug.html"), "w", encoding="utf-8") as f:
            f.write(driver.page_source[:30000])
    except Exception:
        pass

def ms_upload(driver, kind, path, caption):
    orig = driver.current_window_handle
    driver.switch_to.new_window("tab")
    try:
        driver.get("https://www.instagram.com/")
        time.sleep(4)
        _ms_click(driver, [
            "//*[@aria-label='New post']",
            "//*[@aria-label='Create']",
            "//a[@role='link'][.//*[@aria-label='New post']]",
        ])
        time.sleep(2)
        if kind == "STORY":
            _ms_click(driver, ["//*[normalize-space(.)='Story']", "//span[normalize-space(.)='Story']"])
            time.sleep(2)
        driver.find_element(By.XPATH, "//input[@type='file']").send_keys(path)
        time.sleep(5)
        for _ in range(2):
            _ms_click(driver, ["//div[@role='button'][normalize-space(.)='Next']", "//button[normalize-space(.)='Next']"])
            time.sleep(2)
        if kind != "STORY":
            box = driver.find_element(By.XPATH, "//*[@aria-label='Write a caption...' or @aria-label='Write a caption']")
            box.send_keys(caption)
            time.sleep(1)
        _ms_click(driver, ["//div[@role='button'][normalize-space(.)='Share']", "//button[normalize-space(.)='Share']"])
        time.sleep(6)
        return True, "uploaded"
    except Exception as e:
        _ms_dump(driver)
        return False, f"{type(e).__name__}: {e}"
    finally:
        try:
            driver.close()
            driver.switch_to.window(orig)
        except Exception:
            pass

# ---------- loop ----------

def _ms_tick():
    if not DRIVE_ROOT or _MS["driver"] is None:
        return  # browser abhi nahi mila (chat monitor ne get_thread_id nahi chalaya)
    ensure_media_folders()
    if not os.path.isfile(schedule_path()):
        return
    now = datetime.now(MEDIA_PKT)
    with open(schedule_path(), "r", encoding="utf-8") as f:
        items = ms_parse_schedule(f.read(), now)
    posted = load_posted()
    if ms_today_count(posted, now) >= MEDIA_DAILY_CAP:
        return
    if time.time() < posted.get("next_allowed", 0):
        return
    if _MS["chat_busy"] or time.monotonic() - _MS["last_chat_done"] < MEDIA_CHAT_QUIET_SECONDS:
        return
    pending = ms_pending(items, posted, now)
    if not pending:
        return
    it = pending[0]
    path = media_file_path(it["kind"], it["file"])
    caption = ms_make_caption(it["kind"], path)
    print(f"{BLUE}[Media] upload: {it['kind']} {it['file']} | caption: {caption[:50]}{RESET}")
    _MS["uploading"] = True
    try:
        time.sleep(3)
        ok, msg = ms_upload(_MS["driver"], it["kind"], path, caption)
    finally:
        _MS["uploading"] = False
    posted["items"][it["key"]] = {
        "status": "ok" if ok else "fail", "msg": msg, "caption": caption,
        "time": now.isoformat(), "day": now.date().isoformat(),
    }
    if ok:
        posted["next_allowed"] = time.time() + random.uniform(*MEDIA_GAP_RANGE)
    save_posted(posted)
    print(f"{BLUE}[Media] {'ok' if ok else 'fail'}: {it['file']} ({msg}){RESET}")

def _ms_boot():
    """Main file ye function module load ke turant baad chalati hai: folders banao, scheduler thread shuru karo."""
    ensure_media_folders()
    _ms_start_thread()
    print(f"{BLUE}[Media] folder: {media_root()}{RESET}")

MODULE_START = _ms_boot

def _ms_loop():
    while True:
        time.sleep(MEDIA_CHECK_SECONDS)
        try:
            _ms_tick()
        except Exception as e:
            print(f"{BLUE}[Media] error: {type(e).__name__}: {e}{RESET}")
