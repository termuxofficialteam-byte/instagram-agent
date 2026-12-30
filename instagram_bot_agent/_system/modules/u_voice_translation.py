# Voice message ke neeche "View translation" dabata hai. Translated text normal message ki tarah
# chat flow mein aata hai. Jawab wahi zaban mein jata hai jo chat mein pehle se chal rahi hai.

_VT_LAST_CLICK = {}          # row id -> time of last click (spam se bachne ke liye)
_VT_CLICK_GAP = 60.0         # ek voice row par dobara click ke beech kam se kam itna waqt

_vt_original_is_voice_row = is_voice_row
_vt_original_build_system_prompt = build_system_prompt

def _vt_find_translation_control(row):
    """'View translation' ya 'Hide translation' wala control dhoondta hai."""
    try:
        candidates = row.find_elements(By.XPATH, ".//*[@role='button' or self::button or self::span or self::div]")
    except Exception:
        return None
    for el in candidates:
        try:
            label = f"{el.text or ''} {el.get_attribute('aria-label') or ''}".lower()
        except Exception:
            continue
        if "translat" in label:
            return el
    return None

_VT_DEBUG_SEEN = set()

def _vt_debug_row(row):
    """Control na mile to row ke texts/labels ek dafa print karta hai (selector theek karne ke liye)."""
    try:
        key = row.id
    except Exception:
        key = None
    if key in _VT_DEBUG_SEEN:
        return
    _VT_DEBUG_SEEN.add(key)
    try:
        texts = [el.text.strip() for el in row.find_elements(By.XPATH, ".//*") if el.text and el.text.strip()]
        labels = [el.get_attribute("aria-label") for el in row.find_elements(By.XPATH, ".//*[@aria-label]")]
        print(f"{BLUE}[Voice Translation][debug] row texts: {texts[:8]} | labels: {labels[:8]}{RESET}")
    except Exception:
        pass

def is_voice_row(row):
    """Pehle translation control dekhta hai, kyunki voice bubble ka HTML audio tag ke bina bhi ho sakta hai.
       - 'View translation' ho to click karta hai, aur False deta hai (text flow translated text uthayega)
       - 'Hide translation' ho to False deta hai (pehle se translated)
       - control na ho to purana voice detection (audio/aria/text) chalta hai."""
    control = _vt_find_translation_control(row)
    if control is None:
        if _vt_original_is_voice_row(row):
            _vt_debug_row(row)
            return True
        return False
    label = f"{control.text or ''} {control.get_attribute('aria-label') or ''}".lower()
    if "hide" in label:
        return False
    try:
        row_key = row.id
    except Exception:
        row_key = None
    now = time.monotonic()
    last = _VT_LAST_CLICK.get(row_key)
    if last is None or now - last >= _VT_CLICK_GAP:
        try:
            control.click()
            _VT_LAST_CLICK[row_key] = now
            print(f"{BLUE}[Voice Translation] 'View translation' click kiya, text ka intezaar{RESET}")
            time.sleep(1.5)
        except Exception as e:
            print(f"{BLUE}[Voice Translation] click nahi hua: {e}{RESET}")
            return _vt_original_is_voice_row(row)
    return False

def build_system_prompt(mode, rec):
    """Pehle wala prompt + ye rule: jawab wahi zaban mein jo chat mein pehle se chal rahi hai."""
    base = _vt_original_build_system_prompt(mode, rec)
    return base + (
        "\n\n=== ZABAN KA RULE ===\n"
        "Jawab usi zaban mein do jis mein is chat ki pichli baat-cheet ho rahi hai (history dekho). "
        "Agar naya message (jaise voice ka translation) kisi aur zaban mein ho, to bhi jawab chat ki "
        "pehle wali zaban mein hi do. Translation ki zaban ko apni zaban mat banao."
    )
