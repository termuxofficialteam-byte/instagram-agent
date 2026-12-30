# Fixed typing speed: 1 line = 1.5s, 2 line = 2.5s, 3 line = 3.5s (har extra line par +1.0s).
# Ek line ~45 characters ki maani jaati hai.

import math

TYPING_BASE_SECONDS = 0.5        # 1 line = 0.5 + 1.0 = 1.5 second
TYPING_PER_LINE_SECONDS = 1.0
TYPING_CHARS_PER_LINE = 45

def typing_line_count(text):
    n = len(text.strip())
    if n == 0:
        return 0
    return max(1, math.ceil(n / TYPING_CHARS_PER_LINE))

def target_typing_seconds(text):
    lines = typing_line_count(text)
    if lines == 0:
        return 0.0
    return TYPING_BASE_SECONDS + TYPING_PER_LINE_SECONDS * lines

def human_typing(input_box, text):
    """Har harf alag type hota hai (paste nahi). Poori typing ka time target_typing_seconds ke barabar,
    har harf par thora sa farq."""
    if not text:
        return
    total = target_typing_seconds(text)
    per_char = total / len(text)
    for ch in text:
        input_box.send_keys(ch)
        time.sleep(per_char * random.uniform(0.9, 1.1))
    print(f"{BLUE}[Typing] {len(text)} chars, {typing_line_count(text)} line(s), target {total:.1f}s{RESET}")
