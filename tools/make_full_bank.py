# -*- coding: utf-8 -*-
"""合并手写笔记 + FCE + 初中 + 高中词库，统一为带音标和例句的程序数据。"""
import json
import os

BASE = r"D:\workbuddy_space\TOOL\wordlock"
DATA = os.path.join(BASE, "data")
RAW = os.path.join(DATA, "raw")


def load_json(name):
    with open(os.path.join(DATA, name), encoding="utf-8") as f:
        return json.load(f)


def load_jsonl(name):
    path = os.path.join(RAW, name + ".jsonl")
    out = []
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if line:
                try:
                    out.append(json.loads(line))
                except Exception:
                    pass
    return out


def load_ketpet(name):
    path = os.path.join(RAW, name + ".json")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


# 音标/例句索引（小写 -> 原始记录），KET/PET 自带音标例句，无需 enrich
ref = {}
for stage in ["初中", "高中"]:
    for x in load_jsonl(stage):
        w = (x.get("word") or "").strip().lower()
        if w and w not in ref:
            ref[w] = x

words = []
seen = set()


def add(word, meaning, note, source, stage, phonetic="", phonetic_uk="", examples=None):
    key = (word or "").strip().lower()
    if not key or key in seen or not meaning:
        return False
    seen.add(key)
    words.append({
        "word": word.strip(),
        "meaning": meaning.strip(),
        "phonetic": phonetic.strip(),
        "phoneticUk": phonetic_uk.strip(),
        "examples": examples or [],
        "note": note or "",
        "source": source,
        "stage": stage,
    })
    return True


def enrich(word):
    """从开源词库按词形补音标和例句。"""
    r = ref.get((word or "").strip().lower())
    if not r:
        return "", "", []
    ex = []
    for s in (r.get("sentences") or [])[:2]:
        en = (s.get("sentence") or "").strip()
        cn = (s.get("translation") or "").strip()
        if en:
            ex.append({"en": en, "cn": cn})
    return r.get("us") or "", r.get("uk") or "", ex


# 1) 自有手写笔记（优先保留用户笔记释义）
my = load_json("mywords.json")
my_hit = 0
for x in my["words"]:
    ph, phuk, ex = enrich(x["word"])
    if ph or ex:
        my_hit += 1
    add(x["word"], x["meaning"], x.get("note", ""), "mine", "我的笔记", ph, phuk, ex)

# 2) KET（A2 Key）—— 用自带的英式音标 + 中文 + 例句
ket = load_ketpet("ket")
ket_hit = 0
for x in ket:
    w = (x.get("word") or "").strip()
    ipa = (x.get("ipa") or "").strip().strip("/")
    ipa_uk = ipa.split(",")[0].strip() if ipa else ""
    ex = []
    if (x.get("example") or "").strip():
        ex.append({"en": x["example"].strip(), "cn": (x.get("example_zh") or "").strip()})
    if add(w, x.get("zh") or "", "", "ket", "KET A2", ipa_uk, ipa_uk, ex):
        ket_hit += 1

# 3) PET（B1 Preliminary）—— 优先于初中/高中，保证分级标签准确
pet = load_ketpet("pet")
pet_hit = 0
for x in pet:
    w = (x.get("word") or "").strip()
    ipa = (x.get("ipa") or "").strip().strip("/")
    ipa_uk = ipa.split(",")[0].strip() if ipa else ""
    ex = []
    if (x.get("example") or "").strip():
        ex.append({"en": x["example"].strip(), "cn": (x.get("example_zh") or "").strip()})
    if add(w, x.get("zh") or "", "", "pet", "PET B1", ipa_uk, ipa_uk, ex):
        pet_hit += 1

# 4) FCE 托底词
fce = load_json("fce.json")
fce_hit = 0
for x in fce["words"]:
    ph, phuk, ex = enrich(x["word"])
    if ph or ex:
        fce_hit += 1
    add(x["word"], x["meaning"], "", "fce", "FCE B2", ph, phuk, ex)

# 5) 初中词库
for x in load_jsonl("初中"):
    w = (x.get("word") or "").strip()
    trans = x.get("translations") or []
    meaning = "；".join(
        (t.get("type", "") + ". " if t.get("type") else "") + t.get("translation", "")
        for t in trans if t.get("translation")
    )
    ex = []
    for s in (x.get("sentences") or [])[:2]:
        en = (s.get("sentence") or "").strip()
        cn = (s.get("translation") or "").strip()
        if en:
            ex.append({"en": en, "cn": cn})
    add(w, meaning, "", "junior", "初中", x.get("us") or "", x.get("uk") or "", ex)

# 6) 高中词库（含高一）
for x in load_jsonl("高中"):
    w = (x.get("word") or "").strip()
    trans = x.get("translations") or []
    meaning = "；".join(
        (t.get("type", "") + ". " if t.get("type") else "") + t.get("translation", "")
        for t in trans if t.get("translation")
    )
    ex = []
    for s in (x.get("sentences") or [])[:2]:
        en = (s.get("sentence") or "").strip()
        cn = (s.get("translation") or "").strip()
        if en:
            ex.append({"en": en, "cn": cn})
    add(w, meaning, "", "senior", "高中", x.get("us") or "", x.get("uk") or "", ex)

# 7) TOEFL 词表（B2-C1）扩充 FCE，含音标与例句，按词形去重（放在最后，不覆盖 KET/PET/初高中）
toefl = load_ketpet("toefl")
toefl_hit = 0
for x in toefl:
    w = (x.get("word") or "").strip()
    ipa = (x.get("ipa") or "").strip().strip("/")
    ipa_uk = ipa.split(",")[0].strip() if ipa else ""
    ex = []
    if (x.get("example") or "").strip():
        ex.append({"en": x["example"].strip(), "cn": (x.get("example_zh") or "").strip()})
    if add(w, x.get("zh") or "", "", "fce", "FCE B2", ipa_uk, ipa_uk, ex):
        toefl_hit += 1

out = {"words": words}
path = os.path.join(DATA, "full-bank.json")
with open(path, "w", encoding="utf-8") as f:
    json.dump(out, f, ensure_ascii=False, separators=(",", ":"))

from collections import Counter
c = Counter(w["source"] for w in words)
ph = sum(1 for w in words if w["phonetic"])
ex = sum(1 for w in words if w["examples"])
print("total=", len(words), "sources=", dict(c))
print("with phonetic=", ph, "with examples=", ex)
print("my hits=", my_hit, "/", len(my["words"]), " fce hits=", fce_hit, "/", len(fce["words"]))
print("ket added=", ket_hit, "/", len(ket), " pet added=", pet_hit, "/", len(pet))
print("bytes=", os.path.getsize(path))
