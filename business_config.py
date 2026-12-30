"""
Business Mode: configuration store + wizard logic (UI-agnostic).

Ye module koi terminal drawing nahi karta. agent_tui.py isay use karta hai:
  - QUESTIONS, next_question, set_answer, set_text_field   -> wizard ke steps
  - load_config, save_config, reset_config                  -> persistence + history (timestamps ke saath)
  - summary_lines, is_complete                              -> final summary aur "start" ka gate
  - editable_file, read_lines, line_op, preview, save_lines -> product list / business profile editor
  - normalize_phone                                         -> v4.py bhi isi se number saaf karta hai

Sab files DRIVE_ROOT ke andar jati hain:
  _system/business_config.json, _system/business_config_history.json,
  2_Business_Profile/..., 3_Product_List/...
"""

import copy
import difflib
import json
import os
import re
import shutil
from datetime import datetime

CONFIG_NAME = "business_config.json"
HISTORY_NAME = "business_config_history.json"
HISTORY_LIMIT = 200

PRODUCT_FOLDER = "3_Product_List"
PROFILE_FOLDER = "2_Business_Profile"
PRODUCT_DEFAULT = "product_list.txt"
PROFILE_DEFAULT = "business_profile.txt"

PHONE_RE = re.compile(r"^\+\d{10,15}$")
BRAND_RE = re.compile(r"^[A-Za-z0-9._]{1,30}$")   # Instagram username jaise characters

DEFAULTS = {
    "agent_identity": False,
    "brand_name": "",
    "owner_phone": "",
    "product_list_status": "pending",       # pending | edit | approved
    "business_profile_status": "pending",   # pending | edit | approved
    "response_style": "professional",       # professional | friendly | short | detailed
    "response_preview": False,
    "activity_visibility": "important",     # all | important | minimal
    "answered": [],
    "updated": "",
}

STATUS_LABELS = {"pending": "NOT REVIEWED", "edit": "EDIT PENDING", "approved": "APPROVED"}
ACTIVITY_LABELS = {"all": "SHOW ALL ACTIVITY", "important": "IMPORTANT ONLY", "minimal": "MINIMAL"}

# Delivery style business mode mein fixed hai: typing speed aur chunking nahi hoti.
# Isliye iska koi wizard question nahi.

QUESTIONS = [
    {
        "id": "agent_identity",
        "title": "QUESTION 01 — AGENT IDENTITY",
        "text": "Should the Business Agent display its configured identity in its outgoing messages?",
        "kind": "choice",
        "field": "agent_identity",
        "choices": [
            (True, "YES — Show Agent Identity (@BrandName)"),
            (False, "NO — Do not display Agent Identity"),
        ],
        "follow_up": "brand_name",   # YES chunne par brand naam poochna (set_text_field)
    },
    {
        "id": "owner_phone",
        "title": "QUESTION 02 — OWNER CONTACT NUMBER",
        "text": "Order confirm hone par customer ko yahi number bheja jayega "
                "(Pakistan: 03xxxxxxxxx ya +92xxxxxxxxxx).",
        "kind": "phone",
        "field": "owner_phone",
    },
    {
        "id": "product_list",
        "title": "QUESTION 03 — PRODUCT LIST",
        "text": "Does the existing product list need editing?",
        "kind": "choice",
        "field": "product_list_status",
        "choices": [("edit", "YES — Edit Product List"), ("keep", "NO — Product List is already clear.")],
        "store": {"edit": "edit", "keep": "approved"},
        "editor": "product",
    },
    {
        "id": "business_profile",
        "title": "QUESTION 04 — BUSINESS PROFILE",
        "text": "Does the business profile (company, address, contact details) need editing?",
        "kind": "choice",
        "field": "business_profile_status",
        "choices": [("edit", "YES — Edit Business Profile"), ("keep", "NO — Business Profile is already clear.")],
        "store": {"edit": "edit", "keep": "approved"},
        "editor": "profile",
    },
    {
        "id": "response_style",
        "title": "QUESTION 05 — BUSINESS RESPONSE STYLE",
        "text": "Select the preferred business communication style.",
        "kind": "choice",
        "field": "response_style",
        "choices": [
            ("professional", "PROFESSIONAL"),
            ("friendly", "FRIENDLY BUSINESS"),
            ("short", "SHORT & DIRECT"),
            ("detailed", "DETAILED CUSTOMER SUPPORT"),
        ],
    },
    {
        "id": "response_preview",
        "title": "QUESTION 06 — RESPONSE PREVIEW",
        "text": "Should the agent show a response preview before sending business messages?",
        "kind": "choice",
        "field": "response_preview",
        "choices": [(True, "YES"), (False, "NO")],
    },
    {
        "id": "activity_visibility",
        "title": "QUESTION 07 — ACTIVITY VISIBILITY",
        "text": "Should the agent display its operational activity in the terminal?",
        "kind": "choice",
        "field": "activity_visibility",
        "choices": [
            ("all", "SHOW ALL ACTIVITY"),
            ("important", "SHOW IMPORTANT ACTIVITY ONLY"),
            ("minimal", "MINIMAL TERMINAL OUTPUT"),
        ],
    },
]

QUESTION_BY_ID = {q["id"]: q for q in QUESTIONS}


# ---------------- helpers ----------------

def _now():
    return datetime.now().strftime("%Y-%m-%d %H:%M:%S")

def _fresh():
    return copy.deepcopy(DEFAULTS)

def normalize_phone(raw):
    """Pakistan/intl number ko +92... form mein laata hai. Galat ho to '' (empty) return karta hai."""
    s = re.sub(r"[\s\-\(\)\.]", "", str(raw or ""))
    if not s or "PUT_" in s.upper():
        return ""
    if s.startswith("00"):
        s = "+" + s[2:]
    if s.isdigit() and len(s) == 11 and s.startswith("03"):
        s = "+92" + s[1:]
    if s.isdigit() and len(s) == 12 and s.startswith("92"):
        s = "+" + s
    return s if PHONE_RE.fullmatch(s) else ""


# ---------------- wizard logic (koi UI nahi) ----------------

def next_question(cfg):
    """Pehla question jo abhi tak answer nahi hua. Sab ho gaye to None."""
    for q in QUESTIONS:
        if q["id"] not in cfg["answered"]:
            return q
    return None

def progress(cfg):
    """(jawab diye gaye, total) — progress bar ke liye."""
    return len(cfg["answered"]), len(QUESTIONS)

def is_complete(cfg):
    """Sab questions answer, editors band, aur identity ON ho to brand naam bhi. Tab hi agent start ho sakta hai."""
    if next_question(cfg) is not None:
        return False
    if "edit" in (cfg["product_list_status"], cfg["business_profile_status"]):
        return False
    if cfg["agent_identity"] and not cfg["brand_name"]:
        return False
    return True

def _set_field(cfg, field, value):
    old = cfg.get(field)
    if old == value:
        return {}
    cfg[field] = value
    return {field: [old, value]}

def set_answer(cfg, qid, value):
    """Choice ya phone answer set karta hai. Kabhi bhi dobara edit ho sakta hai.
    Badli fields ka dict return karta hai (history ke liye). Galat input par ValueError."""
    q = QUESTION_BY_ID.get(qid)
    if q is None:
        raise KeyError(f"unknown question: {qid}")
    if q["kind"] == "choice":
        allowed = [v for v, _ in q["choices"]]
        if value not in allowed:
            raise ValueError(f"{qid}: galat option {value!r}")
        stored = q.get("store", {}).get(value, value)
    elif q["kind"] == "phone":
        stored = normalize_phone(value)
        if not stored:
            raise ValueError("Number galat hai. Pakistan ke liye 03xxxxxxxxx ya +92xxxxxxxxxx likhein.")
    else:
        raise ValueError(f"{qid}: ye question text input nahi leta")
    changes = _set_field(cfg, q["field"], stored)
    if qid not in cfg["answered"]:
        cfg["answered"].append(qid)
    return changes

def set_text_field(cfg, field, value):
    """Brand naam jaisi text fields. Validation ke baad set karta hai."""
    value = str(value or "").strip()
    if field == "brand_name" and value:
        value = value.lstrip("@")
        if not BRAND_RE.fullmatch(value):
            raise ValueError("Brand naam sirf letters, numbers, . aur _ ka ho (max 30).")
    return _set_field(cfg, field, value)

def finish_editor(cfg, editor):
    """Editor save hone par status 'approved' ho jata hai. editor: 'product' ya 'profile'."""
    field = {"product": "product_list_status", "profile": "business_profile_status"}[editor]
    return _set_field(cfg, field, "approved")

def summary_lines(cfg):
    """Final summary ki lines (UI inhe box mein dikha sakta hai)."""
    if cfg["agent_identity"]:
        identity = f"ENABLED (@{cfg['brand_name']})" if cfg["brand_name"] else "ENABLED (brand naam missing)"
    else:
        identity = "DISABLED"
    rows = [
        ("AGENT IDENTITY", identity),
        ("OWNER CONTACT", cfg["owner_phone"] or "NOT SET"),
        ("DELIVERY STYLE", "INSTANT (business mode)"),
        ("PRODUCT LIST", STATUS_LABELS.get(cfg["product_list_status"], "?")),
        ("BUSINESS PROFILE", STATUS_LABELS.get(cfg["business_profile_status"], "?")),
        ("RESPONSE STYLE", cfg["response_style"].upper()),
        ("RESPONSE PREVIEW", "ENABLED" if cfg["response_preview"] else "DISABLED"),
        ("ACTIVITY VISIBILITY", ACTIVITY_LABELS.get(cfg["activity_visibility"], "?")),
    ]
    lines = [f"  {k:<20} : {v}" for k, v in rows]
    lines.append("")
    lines.append(f"  CONFIGURATION STATUS: {'COMPLETE' if is_complete(cfg) else 'INCOMPLETE'}")
    return lines


# ---------------- persistence + history ----------------

def config_path(drive_root):
    return os.path.join(drive_root, "_system", CONFIG_NAME)

def history_path(drive_root):
    return os.path.join(drive_root, "_system", HISTORY_NAME)

def _quarantine(path):
    """Kharab file ko delete nahi karta, naam badal kar side mein rakhta hai."""
    try:
        os.replace(path, f"{path}.corrupt-{datetime.now().strftime('%Y%m%d-%H%M%S')}")
    except OSError:
        pass

def load_config(drive_root):
    """Saved config load karta hai. File na ho ya kharab ho to defaults (kharab file ka backup ban jata hai)."""
    path = config_path(drive_root)
    if not os.path.exists(path):
        return _fresh()
    try:
        with open(path, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, dict):
            raise ValueError("top level dict nahi")
    except Exception as e:
        _quarantine(path)
        print(f"[BusinessConfig] file kharab thi ({type(e).__name__}); backup bana kar defaults load hue")
        return _fresh()

    cfg = _fresh()
    for key, default in DEFAULTS.items():
        val = data.get(key)
        if val is not None and isinstance(val, type(default)):
            cfg[key] = val
    cfg["answered"] = [a for a in cfg["answered"] if a in QUESTION_BY_ID]
    if cfg["product_list_status"] not in STATUS_LABELS:
        cfg["product_list_status"] = "pending"
    if cfg["business_profile_status"] not in STATUS_LABELS:
        cfg["business_profile_status"] = "pending"
    return cfg

def _append_history(drive_root, changes):
    path = history_path(drive_root)
    try:
        with open(path, "r", encoding="utf-8") as f:
            entries = json.load(f)
        if not isinstance(entries, list):
            entries = []
    except Exception:
        entries = []
    entries.append({"at": _now(), "changes": changes})
    with open(path, "w", encoding="utf-8") as f:
        json.dump(entries[-HISTORY_LIMIT:], f, ensure_ascii=False, indent=2)

def save_config(drive_root, cfg, changes=None):
    """Config atomic tareeqe se save hoti hai. changes diye hon to timestamp ke saath history mein jati hain."""
    path = config_path(drive_root)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    cfg["updated"] = _now()
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(cfg, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    if changes:
        _append_history(drive_root, changes)

def reset_config(drive_root, cfg):
    """Sab settings default par. Purani values history mein RESET ke saath save hoti hain. Naya cfg return."""
    new = _fresh()
    changes = {"RESET": True}
    changes.update({k: [cfg.get(k), v] for k, v in new.items() if cfg.get(k) != v})
    save_config(drive_root, new, changes)
    return new


# ---------------- product list / business profile editor ----------------

def editable_file(drive_root, kind):
    """kind: 'product' ya 'profile'. Folder ki pehli .txt/.md file (README chhod kar), nahi to default naam."""
    folder = os.path.join(drive_root, PRODUCT_FOLDER if kind == "product" else PROFILE_FOLDER)
    os.makedirs(folder, exist_ok=True)
    for name in sorted(os.listdir(folder)):
        if name.lower().endswith((".txt", ".md")) and name != "README.txt" and not name.startswith("."):
            return os.path.join(folder, name)
    return os.path.join(folder, PRODUCT_DEFAULT if kind == "product" else PROFILE_DEFAULT)

def read_lines(path):
    if not os.path.exists(path):
        return []
    with open(path, "r", encoding="utf-8", errors="ignore") as f:
        return f.read().splitlines()

def line_op(lines, op, index=None, text=""):
    """Ek change: add / update / remove. Original list nahi chhedta, naya list return karta hai."""
    out = list(lines)
    if op == "add":
        if text.strip():
            out.append(text.strip())
    elif op in ("update", "remove"):
        if index is None or not (0 <= index < len(out)):
            raise IndexError("line number galat hai")
        if op == "update":
            out[index] = text.strip()
        else:
            del out[index]
    else:
        raise ValueError(f"unknown op: {op}")
    return out

def preview(old_lines, new_lines):
    """Save se pehle dikhane ke liye unified diff lines."""
    return list(difflib.unified_diff(old_lines, new_lines, "current", "preview", lineterm=""))

def save_lines(path, lines):
    """Save karta hai. Purani file .bak mein copy hoti hai (koi bhi galti ho to wapas le sakte hain)."""
    os.makedirs(os.path.dirname(path), exist_ok=True)
    if os.path.exists(path):
        shutil.copy2(path, path + ".bak")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write("\n".join(lines) + ("\n" if lines else ""))
    os.replace(tmp, path)


# ---------------- terminal wizard (agent_tui ke bina bhi chalta hai) ----------------

def _pick(ask, out, n):
    """1..n ke beech option chunwata hai."""
    while True:
        raw = ask("Option number likhein: ").strip()
        if raw.isdigit() and 1 <= int(raw) <= n:
            return int(raw) - 1
        out(f"  ✗ 1 se {n} tak number likhein")

def _show_diff(out, old, new):
    d = preview(old, new)
    out("\n".join(d) if d else "  (koi tabdeeli nahi)")

def _ask_text_field(drive_root, cfg, field, ask, out):
    while True:
        try:
            changes = set_text_field(cfg, field, ask("> ").strip())
            save_config(drive_root, cfg, changes)
            return
        except ValueError as e:
            out(f"  ✗ {e}")

def _run_editor(drive_root, cfg, kind, ask, out):
    """Product list / business profile ka editor. Save se pehle preview; save par status 'approved'."""
    path = editable_file(drive_root, kind)
    original = read_lines(path)
    lines = list(original)
    out(f"\nFile: {path}")
    out("Yahan se hi line add / update / remove kar sakte hain. Save se pehle preview zaroor dekhein.")
    while True:
        out(f"\n--- {os.path.basename(path)} ({len(lines)} lines) ---")
        for i, ln in enumerate(lines, 1):
            out(f"  {i:>3}. {ln}")
        out("  [A] Add   [U] Update   [R] Remove   [P] Preview   [S] Save & continue")
        cmd = ask("Command: ").strip().lower()
        try:
            if cmd == "a":
                lines = line_op(lines, "add", text=ask("Nayi line: "))
            elif cmd == "u":
                idx = int(ask("Line number: ")) - 1
                lines = line_op(lines, "update", idx, ask("Nayi text: "))
            elif cmd == "r":
                idx = int(ask("Line number: ")) - 1
                lines = line_op(lines, "remove", idx)
            elif cmd == "p":
                _show_diff(out, original, lines)
            elif cmd == "s":
                _show_diff(out, original, lines)
                if ask("Save karein? (y/n): ").strip().lower() == "y":
                    save_lines(path, lines)
                    changes = finish_editor(cfg, kind)
                    save_config(drive_root, cfg, changes or {f"{kind}_saved": path})
                    out("  ✓ Save ho gaya (purani file .bak mein hai)")
                    return
            else:
                out("  ✗ galat command")
        except (ValueError, IndexError) as e:
            out(f"  ✗ {e}")

def _ask_question(drive_root, cfg, q, ask, out):
    """Ek question poochta hai aur answer turant save karta hai (follow-up aur editor bhi)."""
    out(f"\n{q['title']}\n{q['text']}")
    if q["kind"] == "phone":
        while True:
            try:
                changes = set_answer(cfg, q["id"], ask("Number: ").strip())
                save_config(drive_root, cfg, changes)
                return
            except ValueError as e:
                out(f"  ✗ {e}")
    for i, (_, label) in enumerate(q["choices"], 1):
        out(f"  [{i}] {label}")
    value = q["choices"][_pick(ask, out, len(q["choices"]))][0]
    changes = set_answer(cfg, q["id"], value)
    save_config(drive_root, cfg, changes)
    if q.get("follow_up") == "brand_name" and value is True:
        out("Brand naam (bina @, sirf letters/numbers/. _):")
        _ask_text_field(drive_root, cfg, "brand_name", ask, out)
    if q.get("editor") and cfg[q["field"]] == "edit":
        _run_editor(drive_root, cfg, q["editor"], ask, out)

def _fill_missing(drive_root, cfg, ask, out):
    """Jo bhi abhi adhoora hai (question, brand, ya editor) wo poora karwata hai."""
    while True:
        q = next_question(cfg)
        if q is not None:
            _ask_question(drive_root, cfg, q, ask, out)
            continue
        if cfg["agent_identity"] and not cfg["brand_name"]:
            out("Brand naam abhi set nahi hai:")
            _ask_text_field(drive_root, cfg, "brand_name", ask, out)
            continue
        pending = next((qq for qq in QUESTIONS if qq.get("editor") and cfg[qq["field"]] == "edit"), None)
        if pending is None:
            return
        _run_editor(drive_root, cfg, pending["editor"], ask, out)

def _edit_menu(drive_root, cfg, ask, out):
    out("Kaunsa question dobara edit karna hai?")
    for i, q in enumerate(QUESTIONS, 1):
        out(f"  [{i}] {q['title']}")
    _ask_question(drive_root, cfg, QUESTIONS[_pick(ask, out, len(QUESTIONS))], ask, out)

def run_wizard_cli(drive_root, ask=input, out=print):
    """Business configuration wizard. Returns (cfg, action) — action 'start' ya 'cancel'.
    Pehle se save config ho to questions dobara nahi poochhe jaate, seedha summary aati hai."""
    cfg = load_config(drive_root)
    out("\n╔════════ BUSINESS CONFIGURATION ════════╗")
    _fill_missing(drive_root, cfg, ask, out)
    while True:
        out("\n" + "\n".join(summary_lines(cfg)))
        out("╚════════════════════════════════════════╝")
        out("  [1] CONFIRM & START BUSINESS AGENT")
        out("  [2] EDIT CONFIGURATION")
        out("  [3] CANCEL")
        out("  [4] RESET BUSINESS CONFIGURATION")
        choice = _pick(ask, out, 4)
        if choice == 0:
            if is_complete(cfg):
                return cfg, "start"
            out("  ✗ Config abhi adhoori hai, pehle baaki jawab poore karein")
            _fill_missing(drive_root, cfg, ask, out)
        elif choice == 1:
            _edit_menu(drive_root, cfg, ask, out)
        elif choice == 2:
            return cfg, "cancel"
        else:
            cfg = reset_config(drive_root, cfg)
            _fill_missing(drive_root, cfg, ask, out)
