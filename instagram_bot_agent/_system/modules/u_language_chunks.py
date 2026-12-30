# Language, short answers, chunked sending, aur har 5 jawab mein ek random sawal (usi topic par).
# 1) Jawab usi zaban mein jo chat mein chal rahi hai (input ki zaban).
# 2) Jawab 2.5 line se lamba nahi (lagbhag 112 characters). Tukdon mein bhejna: aadha line, phir 1 line, phir 1.5 line.
# 3) Har 5 jawab ke cycle mein ek random number par sawal: wo jawab aadha jawab, aadha sawal hota hai.
# 4) Alag se auto-sawal (dost chup hone par) band hai, taake double message na aaye.

QUESTION_CYCLE = 5
MAX_REPLY_CHARS = 112            # 2.5 lines (45 characters = 1 line)
CHUNK_LIMITS = [22, 45, 67]      # aadha line, 1 line, 1.5 line

_lc_original_build_system_prompt = build_system_prompt

def build_system_prompt(mode, rec):
    base = _lc_original_build_system_prompt(mode, rec)
    return base + (
        "\n\n=== CONNECTOR RULES (sab se zaroori) ===\n"
        "Is prompt ke saath jo connector modules ke tools aur instructions hain, un sab ke mutabiq jawab do. "
        "Jo instruction connector mein likhi hai, wo is prompt ki kisi aur baat se upar hai.\n"
        "=== ZABAN (sabse zaroori) ===\n"
        "Jawab UNHI ki zaban mein do jis mein dost ka AAKHRI message hai. Agar dost ne zaban badal di "
        "(jaise Marathi se English), to tum bhi turant nayi zaban mein jawab do. Pichli baat-cheet ki zaban "
        "ko mat dekho, wo sirf context hai, zaban ka faisla nahi karti.\n"
        "=== LAMBAI AUR HUMANITY ===\n"
        "Jawab chhota aur insani rakho: 1 se 2 chhote jumle, 2.5 line se lamba nahi. "
        "Koi lecture ya detailed explanation mat do, jaise AI deta hai."
    )

def limit_reply_length(text, max_chars=MAX_REPLY_CHARS):
    """Jawab ko max_chars tak rakhta hai: pehle sentence ke end par, nahi to word ke end par cut."""
    t = " ".join(text.split())
    if len(t) <= max_chars:
        return t
    cut = t[:max_chars]
    end = max(cut.rfind("."), cut.rfind("?"), cut.rfind("!"))
    if end >= max_chars // 2:
        return cut[:end + 1]
    return cut.rsplit(" ", 1)[0].rstrip(",;:")

def split_reply_chunks(text):
    """Jawab ko tukdon mein: pehla chhota, phir aur lamba (CHUNK_LIMITS ke mutabiq)."""
    words = text.split()
    chunks, cur, idx = [], "", 0
    for w in words:
        limit = CHUNK_LIMITS[min(idx, len(CHUNK_LIMITS) - 1)]
        cand = f"{cur} {w}".strip()
        if cur and len(cand) > limit:
            chunks.append(cur)
            idx += 1
            cur = w
        else:
            cur = cand
    if cur:
        chunks.append(cur)
    return chunks

def _lc_is_question_turn(state):
    """Cycle ka random slot: 5 jawab mein se ek par sawal."""
    if "q_slot" not in state:
        state["q_pos"] = 0
        state["q_slot"] = random.randint(1, QUESTION_CYCLE)
    return state["q_pos"] + 1 == state["q_slot"]

def _lc_advance_cycle(state):
    state["q_pos"] = state.get("q_pos", 0) + 1
    if state["q_pos"] >= QUESTION_CYCLE:
        state["q_pos"] = 0
        state["q_slot"] = random.randint(1, QUESTION_CYCLE)

def question_hint(state, incoming_text):
    if _lc_is_question_turn(state) and not (state["history"] and state["history"][-1]["role"] == "assistant"
                                            and state["history"][-1]["content"].strip().endswith("?")):
        return ("Is jawab mein aadha hissa seedha jawab ho, aur aadha hissa usi topic par ek chhota sawal. "
                "Total 2.5 line se zyada nahi.")
    return "Is baar sawal mat poochna. Sirf chhota jawab do, 2.5 line se zyada nahi."

def ask_question(driver, state, rec):
    """Dost chup hone par ya boring signal par alag se sawal bhejne ka function band hai.
    Sawal ab sirf jawab ke andar (5 ke cycle mein random slot par) aata hai, taake double message na ho."""
    return None

def process_reply(driver, state, rec, batch):
    """Jawab banata hai, tukdon mein bhejta hai. Beech mein dost ne likha to baaki tukde rok kar combine karta hai."""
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
    reply = limit_reply_length(reply)
    if not reply:
        return
    chunks = split_reply_chunks(reply)
    for i, part in enumerate(chunks):
        input_box = type_reply(driver, part)
        time.sleep(DEBOUNCE_SECONDS)
        fresh = collect_fresh(driver, state)
        if fresh:
            clear_input(input_box)
            print(f"{BLUE}[Jarvis Log] Naya message aaya, baaki tukde rok kar combine kar rahe hain{RESET}")
            state["pending"] = batch + fresh
            state["last_new"] = time.monotonic()
            return
        finish_send(driver, input_box)
        label = f"[Doosra shakhs]: {incoming_text}" if i == 0 else None
        record_bot_message(state, rec, label, part)
        if i < len(chunks) - 1:
            time.sleep(random.uniform(1.0, 2.0))
    _lc_advance_cycle(state)
    drift_typing_state()
