# Sidebar watcher: inbox list mein naye/unread messages dhoondta hai, unhe queue mein daalta hai,
# aur jab bot free ho to us chat par click karke switch karta hai. Naye chat ka pehla message "naya" rehta hai.
# Ye module connector ke aakhri slot par hona chahiye (process_reply aur visible_messages ko wrap karta hai).

SIDEBAR_INTERVAL = 7.0        # sidebar kitni der baad padha jaye (seconds)
SIDEBAR_IDLE_SECONDS = 5.0    # jawab khatam hone ke itni der baad hi switch hoga
_SD = {
    "busy": False,
    "last_done": 0.0,
    "queue": [],
    "seen_preview": {},
    "baseline_done": False,
    "skip_tid": None,
}

_sd_prev_process_reply = process_reply
_sd_prev_visible_messages = visible_messages

def process_reply(driver, state, rec, batch):
    """Jawab ke dauraan 'busy' true rehta hai, taake sidebar switch na kare."""
    _SD["busy"] = True
    try:
        return _sd_prev_process_reply(driver, state, rec, batch)
    finally:
        _SD["busy"] = False
        _SD["last_done"] = time.monotonic()

def visible_messages(driver):
    """Naye chat ke pehle open par aakhri (naya) dost ka message 'seen' nahi hota, taake jawab mile."""
    msgs = _sd_prev_visible_messages(driver)
    tid = _SD.get("skip_tid")
    if tid and msgs and get_thread_id(driver) == tid:
        _SD["skip_tid"] = None
        if not msgs[-1][1]:
            msgs = msgs[:-1]
    return msgs

def _sd_is_unread(driver, link):
    try:
        label = (link.get_attribute("aria-label") or "").lower()
        if "unread" in label:
            return True
        return bool(driver.execute_script(
            "const el = arguments[0];"
            "for (const n of el.querySelectorAll('*')) {"
            "  const fw = parseInt(getComputedStyle(n).fontWeight) || 0;"
            "  if (fw >= 600 && n.innerText && n.innerText.trim()) return true;"
            "  const al = ((n.getAttribute && n.getAttribute('aria-label')) || '').toLowerCase();"
            "  if (al.includes('unread')) return true;"
            "}"
            "return false;",
            link,
        ))
    except Exception:
        return False

def _sd_scan_sidebar(driver):
    """Sidebar ke sab threads: [(thread_id, preview, unread)]."""
    out, seen = [], set()
    try:
        links = driver.find_elements(By.XPATH, "//a[contains(@href,'/direct/t/')]")
    except Exception:
        return out
    for a in links:
        try:
            m = re.search(r"/direct/t/(\d+)", a.get_attribute("href") or "")
            if not m or m.group(1) in seen:
                continue
            seen.add(m.group(1))
            out.append((m.group(1), (a.text or "").strip(), _sd_is_unread(driver, a)))
        except Exception:
            continue
    return out

def _sd_tick(driver):
    """Ek baar sidebar padhta hai aur naye/unread threads queue mein daalta hai."""
    cur = get_thread_id(driver)
    items = _sd_scan_sidebar(driver)
    for tid, preview, unread in items:
        if tid == cur:
            _SD["seen_preview"][tid] = preview
            continue
        prev = _SD["seen_preview"].get(tid)
        changed = _SD["baseline_done"] and prev is not None and preview and preview != prev
        _SD["seen_preview"][tid] = preview
        if (unread or changed) and tid not in _SD["queue"]:
            _SD["queue"].append(tid)
            print(f"{BLUE}[Sidebar] naya message: {tid} | {preview[:40]}{RESET}")
    _SD["baseline_done"] = True

def _sd_switch(driver, tid):
    """Sidebar mein us chat par click karta hai. Pehli dafa wali chat ho to aakhri message ko naya rakhta hai."""
    first_visit = tid not in load_registry()
    _SD["skip_tid"] = tid if first_visit else None
    try:
        links = driver.find_elements(By.XPATH, f"//a[contains(@href,'/direct/t/{tid}')]")
        if not links:
            _SD["skip_tid"] = None
            return False
        links[0].click()
    except Exception as e:
        _SD["skip_tid"] = None
        print(f"{BLUE}[Sidebar] click nahi hua {tid}: {e}{RESET}")
        return False
    for _ in range(10):
        time.sleep(1)
        if get_thread_id(driver) == tid:
            print(f"{BLUE}[Sidebar] chat switch: {tid} ({'naya' if first_visit else 'purana'}){RESET}")
            return True
    _SD["skip_tid"] = None
    return False

def _sd_watch_loop(driver):
    print(f"{BLUE}[Sidebar] watcher chal raha hai{RESET}")
    while True:
        time.sleep(SIDEBAR_INTERVAL)
        try:
            _sd_tick(driver)
            idle = (not _SD["busy"]) and (time.monotonic() - _SD["last_done"] >= SIDEBAR_IDLE_SECONDS)
            if _SD["queue"] and idle:
                tid = _SD["queue"].pop(0)
                _sd_switch(driver, tid)
        except Exception as e:
            print(f"{BLUE}[Sidebar] error: {type(e).__name__}: {e}{RESET}")

def start_stark_module(account_name="Business"):
    chrome_options = Options()
    chrome_options.add_experimental_option("detach", True)
    chrome_options.add_argument(f"--user-data-dir={PROFILE_DIR}")
    chrome_options.add_argument("--no-first-run")
    chrome_options.add_argument("--no-default-browser-check")
    driver = webdriver.Chrome(service=Service(ChromeDriverManager().install()), options=chrome_options)
    driver.maximize_window()
    driver.get(INBOX_URL)
    wait_for_login(driver)
    threading.Thread(target=monitor_and_reply, args=(driver,), daemon=True).start()
    threading.Thread(target=_sd_watch_loop, args=(driver,), daemon=True).start()
    return "Surveillance mode active. Sidebar watch on."
