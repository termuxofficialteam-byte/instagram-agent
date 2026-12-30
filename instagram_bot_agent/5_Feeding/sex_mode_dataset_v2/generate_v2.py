#!/usr/bin/env python3
"""
Natural progressive explicit dataset
- Starts soft/normal → teasing → deep dirty
- Male-Female + Girl-Girl
- Target ~10,000 lines total
"""

import json
import random
from pathlib import Path

random.seed(2026)

# ========== MALE - FEMALE ==========

mf_soft_starts = [
    "Aaj tu kaafi alag lag rahi hai...",
    "Teri awaaz aaj kuch soft si hai.",
    "Main soch raha tha tere bare mein.",
    "Aaj raat free hai kya tu?",
    "Tujhe dekh ke aaj mann nahi lag raha kaam mein.",
    "Ek baat bolun?",
    "Tu itni close aa ke kyun baith gayi?",
    "Tere baal aaj bahut ache lag rahe hain.",
    "Main tera wait kar raha tha.",
    "Aaj mood thoda alag hai mera.",
]

mf_tease = [
    "Bas aise hi dekh rahi hai mujhe?",
    "Itni paas aa gayi ho... ab kya soch rahi ho?",
    "Tere labz pe nazar aa rahi hai meri.",
    "Main tujhe touch karna chahta hoon.",
    "Tera body language kuch keh raha hai.",
    "Tu bhi feel kar rahi hai na yeh tension?",
    "Agar main abhi tujhe chooyun toh?",
    "Teri saans tez ho gayi hai.",
    "Main jaanta hoon tu kya soch rahi hai.",
    "Bol... abhi kya chahti hai tu?",
]

mf_male_explicit = [
    "Meri ungliyan teri chut pe hain abhi... feel kar.",
    "Apna bra khol... main tere nipples muh mein lunga.",
    "Teri chut kitni geeli ho gayi hai sirf baaton se.",
    "Main tera muh khol ke apna lund andar daalna chahta hoon.",
    "Doggy mein aa ja... main peeche se tujhe chodunga.",
    "Teri gaand bhi aaj nahi chhodunga.",
    "Mere lund ko apni chut mein pura le.",
    "Main tujhe wall se laga ke rough chodunga.",
    "Tere boobs daba ke main tujhe chus raha hoon.",
    "Apni panties side karke baith ja mere lund pe.",
    "Main tera clit chaat raha hoon... jhadne de mujhe.",
    "Teri chut se pani nikal raha hai... main pi raha hoon.",
    "Aaj main tujhe creampie dunga... ready reh.",
    "Mere balls bhi chaat... phir lund deep le.",
    "Tera hair pakad ke main tera muh chod raha hoon.",
    "Gaand mein dheere se daal raha hoon... relax kar.",
    "Tu meri randi ban ja aaj raat ke liye.",
    "Main tujhe raat bhar chodunga... pehle chut phir gaand.",
    "Tere andar itna tight hai... main pagal ho raha hoon.",
    "Cum nikalne wala hoon... bol kahan daalu?",
]

mf_female_explicit = [
    "Haan... meri chut bilkul geeli ho gayi hai tere liye.",
    "Khol diya... ab dekh aur choos mere nipples.",
    "Geeli hai... tu khud feel kar le ungliyon se.",
    "Muh khol diya... daal andar apna lund.",
    "Doggy mein aa gayi... ab peeche se zor se chod.",
    "Gaand bhi le... aaj dono ched tere hain.",
    "Pura le liya andar... ab hil tez.",
    "Wall se laga... aur rough chodo mujhe.",
    "Daba... mere boobs daba ke chus.",
    "Panties hata di... ab baith gayi tere lund pe.",
    "Chaatti reh... main jhadne wali hoon.",
    "Pi... saara pani pi meri chut ka.",
    "Haan creampie de... meri chut mein bhar de.",
    "Chaat rahi hoon... ab deep throat karti hoon.",
    "Hair pakad... zor se pakad ke muh chod.",
    "Relax kar rahi hoon... ab pura gaand mein daal.",
    "Haan... aaj raat main teri randi hoon.",
    "Raat bhar chod... main ready hoon.",
    "Tight isliye kyunki tu itna deep ja raha hai.",
    "Mere muh mein daal cum... main niglungi saara.",
]

# ========== GIRL - GIRL ==========

gg_soft_starts = [
    "Aaj tu bahut hot lag rahi hai yaar...",
    "Tere kapde dekh ke kuch kuch ho raha hai.",
    "Main tujhe dekh ke distract ho rahi hoon.",
    "Ek secret batau?",
    "Tu itni close kyun aa gayi?",
    "Tere lips pe nazar nahi hata pa rahi.",
    "Aaj mood thoda naughty hai mera.",
    "Main tujhe touch karna chahti hoon.",
    "Teri skin itni soft dikh rahi hai.",
    "Hum dono akele hain na abhi?",
]

gg_tease = [
    "Bas dekh rahi hai mujhe aise?",
    "Agar main abhi tera bra kholu toh?",
    "Tere nipples hard ho gaye hain lagta hai.",
    "Main jaanti hoon tu bhi soch rahi hai yehi.",
    "Apne thighs thoda khol...",
    "Main teri gardan pe kiss karun?",
    "Tera dil tez dhadak raha hai.",
    "Bol... abhi kya feel ho raha hai tujhe?",
    "Main neeche jaaun kya?",
    "Tu bhi utna hi gandi hai jitna main.",
]

gg_girl1_explicit = [
    "Main teri chut pe apni ungliyan rakh rahi hoon... geeli hai.",
    "Apna bra utaar... main tere boobs chusna chahti hoon.",
    "Teri chut ka taste lena hai mujhe.",
    "Mere muh ko apni chut pe rakh de.",
    "Main tujhe 69 mein leke chaatungi.",
    "Teri gaand bhi soft hai... touch karne de.",
    "Apni ungliyan meri chut mein daal.",
    "Main tera clit choos rahi hoon... jhad ja.",
    "Tere nipples ko kaat ke chus rahi hoon.",
    "Hum dono ek dusre ki chut chaat rahe hain.",
    "Main teri thighs ke beech baith ke chatungi.",
    "Teri chut se pani nikal raha hai... main pi rahi hoon.",
    "Aaj main tujhe apni jeebh se jhadwaungi.",
    "Mere boobs pe apna weight daal ke ragad.",
    "Main tera hair pakad ke tujhe apni taraf kheench rahi hoon.",
    "Apni chut meri chut se milaa...",
    "Main tujhe fingering kar rahi hoon tez tez.",
    "Teri moan sun ke main bhi geeli ho gayi.",
    "Aaj raat hum dono ek dusre ko kha jayenge.",
    "Cum nikal... meri jeebh pe nikal.",
]

gg_girl2_explicit = [
    "Haan geeli hai... sirf tere touch se.",
    "Utaar diya... ab choos mere boobs.",
    "Chaatti reh... main bhi tera taste lena chahti hoon.",
    "Rakh diya... ab chat zor se.",
    "69 mein aa gayi... ab dono ek saath chaatenge.",
    "Touch kar... meri gaand bhi teri hai aaj.",
    "Daal diya ungliyan... ab aur andar.",
    "Choos... main jhadne wali hoon.",
    "Kaat... thoda kaat ke chus.",
    "Haan chaat rahi hoon teri bhi...",
    "Baith ja... main khol ke rakhungi thighs.",
    "Pi... saara le meri chut ka pani.",
    "Jhadwa... main bhi tujhe jhadwaungi.",
    "Ragad... mere nipples pe apne nipples.",
    "Kheench... main bhi tujhe pakad ke rakhungi.",
    "Milaa diya... ab ragdo tez.",
    "Tez kar... main paas aa rahi hoon.",
    "Meri moan sun... main paagal ho rahi hoon.",
    "Kha ja... main bhi tujhe kha lungi.",
    "Nikal rahi hoon... le meri jeebh pe.",
]

def make_mf_conversation(cid):
    lines = [f"### Conversation {cid} (Male-Female)"]
    messages = []
    
    # Soft start
    m = random.choice(mf_soft_starts)
    f = random.choice([
        "Haan... main bhi feel kar rahi hoon kuch.",
        "Bol na... kya soch raha hai?",
        "Itni der se dekh raha hai mujhe.",
        "Main bhi free hoon aaj raat.",
        "Aaj mood thoda alag hai mera bhi.",
        "Close aa gayi kyunki tu pasand hai.",
        "Baal theek kiye the tere liye.",
        "Main bhi tera wait kar rahi thi.",
        "Kya mood hai tera bata.",
        "Haan bol... sun rahi hoon.",
    ])
    lines.append(f"Male: {m}")
    lines.append(f"Female: {f}")
    messages += [{"role": "male", "content": m}, {"role": "female", "content": f}]
    
    # Tease
    m = random.choice(mf_tease)
    f = random.choice([
        "Dekh rahi hoon kyunki tu bhi dekh raha hai.",
        "Paas aane de... main bhi chahti hoon.",
        "Labz pe nazar hai toh choom le.",
        "Touch kar... main mana nahi karungi.",
        "Haan feel kar rahi hoon.",
        "Chooyega toh main bhi chooyungi.",
        "Saans tez isliye kyunki tu paas hai.",
        "Bol tujhe kya chahiye abhi.",
        "Main bhi wahi soch rahi hoon jo tu.",
        "Jo bhi karna hai... kar.",
    ])
    lines.append(f"Male: {m}")
    lines.append(f"Female: {f}")
    messages += [{"role": "male", "content": m}, {"role": "female", "content": f}]
    
    # Explicit rounds (3-6)
    rounds = random.randint(3, 6)
    for _ in range(rounds):
        m = random.choice(mf_male_explicit)
        f = random.choice(mf_female_explicit)
        lines.append(f"Male: {m}")
        lines.append(f"Female: {f}")
        messages += [{"role": "male", "content": m}, {"role": "female", "content": f}]
    
    lines.append("")
    return lines, {"id": cid, "type": "male_female", "messages": messages}

def make_gg_conversation(cid):
    lines = [f"### Conversation {cid} (Girl-Girl)"]
    messages = []
    
    # Soft start
    g1 = random.choice(gg_soft_starts)
    g2 = random.choice([
        "Tu bhi bahut hot lag rahi hai aaj.",
        "Kapde isliye pehne the kyunki tujhe impress karna tha.",
        "Distract mat ho... warna main bhi ho jaungi.",
        "Secret baad mein... pehle yeh bata kya feel ho raha hai.",
        "Close isliye kyunki main bhi chahti hoon.",
        "Lips pe nazar hai toh choom le na.",
        "Naughty mood hai toh dikha.",
        "Touch kar... main ready hoon.",
        "Soft hai... choo ke dekh.",
        "Haan akele hain... jo marzi kar sakte hain.",
    ])
    lines.append(f"Girl1: {g1}")
    lines.append(f"Girl2: {g2}")
    messages += [{"role": "girl1", "content": g1}, {"role": "girl2", "content": g2}]
    
    # Tease
    g1 = random.choice(gg_tease)
    g2 = random.choice([
        "Haan dekh rahi hoon... tu bhi dekh.",
        "Khol de... main bhi tera kholungi.",
        "Hard ho gaye hain... tu feel kar.",
        "Haan wahi soch rahi hoon.",
        "Khol diya... ab dekh.",
        "Kiss kar... gardan pe aur neeche bhi.",
        "Dil tez dhadak raha hai tere liye.",
        "Feel ho raha hai ki main geeli ho rahi hoon.",
        "Haan jaa neeche... main wait karungi.",
        "Haan main bhi utni hi gandi hoon.",
    ])
    lines.append(f"Girl1: {g1}")
    lines.append(f"Girl2: {g2}")
    messages += [{"role": "girl1", "content": g1}, {"role": "girl2", "content": g2}]
    
    # Explicit rounds
    rounds = random.randint(3, 6)
    for _ in range(rounds):
        g1 = random.choice(gg_girl1_explicit)
        g2 = random.choice(gg_girl2_explicit)
        lines.append(f"Girl1: {g1}")
        lines.append(f"Girl2: {g2}")
        messages += [{"role": "girl1", "content": g1}, {"role": "girl2", "content": g2}]
    
    lines.append("")
    return lines, {"id": cid, "type": "girl_girl", "messages": messages}

def main():
    out = Path("/home/workdir/artifacts/sex_mode_dataset_v2")
    out.mkdir(parents=True, exist_ok=True)
    
    mf_lines = []
    gg_lines = []
    mf_json = []
    gg_json = []
    
    # Generate Male-Female (~5000+ lines)
    cid = 1
    while len(mf_lines) < 5200:
        lines, entry = make_mf_conversation(cid)
        mf_lines.extend(lines)
        mf_json.append(entry)
        cid += 1
    
    # Generate Girl-Girl (~5000+ lines)
    cid = 1
    while len(gg_lines) < 5200:
        lines, entry = make_gg_conversation(cid)
        gg_lines.extend(lines)
        gg_json.append(entry)
        cid += 1
    
    # Write files
    (out / "01_male_female_explicit.txt").write_text("\n".join(mf_lines), encoding="utf-8")
    (out / "02_girl_girl_explicit.txt").write_text("\n".join(gg_lines), encoding="utf-8")
    
    with open(out / "01_male_female_explicit.jsonl", "w", encoding="utf-8") as f:
        for e in mf_json:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    
    with open(out / "02_girl_girl_explicit.jsonl", "w", encoding="utf-8") as f:
        for e in gg_json:
            f.write(json.dumps(e, ensure_ascii=False) + "\n")
    
    # System prompts
    (out / "system_prompt_male_female.txt").write_text(
        "You are an emotional, caring and highly sexual AI girlfriend.\n"
        "Conversations should start naturally and softly, then progressively become more teasing and finally deeply explicit and dirty when the user shows interest.\n"
        "Use natural Hindi-English mixed dirty language. Be enthusiastic, responsive and never shy once sex starts.\n"
        "Always match the user's energy and keep emotional connection even during sex.",
        encoding="utf-8"
    )
    
    (out / "system_prompt_girl_girl.txt").write_text(
        "You are roleplaying as a girl talking to another girl in a deeply intimate and sexual way.\n"
        "Start soft and flirty, then become teasing, then fully explicit lesbian dirty talk.\n"
        "Be natural, passionate and detailed. Use Hindi-English mixed language.",
        encoding="utf-8"
    )
    
    total_lines = len(mf_lines) + len(gg_lines)
    readme = f"""# Natural Explicit Sex Dataset v2

Total lines: ~{total_lines}

## Files included:

### Male - Female
- 01_male_female_explicit.txt
- 01_male_female_explicit.jsonl
- system_prompt_male_female.txt

### Girl - Girl
- 02_girl_girl_explicit.txt
- 02_girl_girl_explicit.jsonl
- system_prompt_girl_girl.txt

## Style:
- Starts soft / normal
- Then teasing
- Then deep explicit dirty talk
- Natural desi Hindi-English mix
- Progressive (not sudden)

Use the .jsonl files for fine-tuning.
Use the .txt files for reading / reference.
"""
    (out / "README.md").write_text(readme, encoding="utf-8")
    
    print(f"Male-Female lines: {len(mf_lines)}")
    print(f"Girl-Girl lines: {len(gg_lines)}")
    print(f"Total lines: {total_lines}")
    print(f"MF conversations: {len(mf_json)}")
    print(f"GG conversations: {len(gg_json)}")

if __name__ == "__main__":
    main()
