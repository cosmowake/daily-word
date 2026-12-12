#!/usr/bin/env python3
"""Собирает data/words.csv (word,level,pos) из открытых списков CEFR.

Источник: https://github.com/openlanguageprofiles/olp-en-cefrj
  A1–B2 — CEFR-J Vocabulary Profile, C1–C2 — Octanove Vocabulary Profile.
"""
import collections
import csv
import io
import re
import urllib.request
from pathlib import Path

BASE = "https://raw.githubusercontent.com/openlanguageprofiles/olp-en-cefrj/master/"
FILES = ("cefrj-vocabulary-profile-1.5.csv", "octanove-vocabulary-profile-c1c2-1.0.csv")
OUT = Path(__file__).resolve().parent.parent / "data" / "words.csv"
LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")

# Служебные части речи: такие строки отбрасываются ещё до расчёта уровня,
# иначе will (завещание) получил бы A1 от модального глагола will.
FUNCTION_POS = {
    "determiner", "article", "pronoun", "number", "numeral", "auxiliary", "modal",
    "modal auxiliary", "be-verb", "do-verb", "have-verb", "infinitive-to",
}
# Опечатки исходника: (слово, часть речи) -> правильная часть речи.
POS_FIXES = {
    ("batter", ""): "verb", ("remonstrate", "vern"): "verb", ("exaggerate", "noun"): "verb",
    ("enviable", "adverb"): "adjective", ("anticancer", "noun"): "adjective", ("antipollution", "noun"): "adjective",
}


def download(name):
    with urllib.request.urlopen(BASE + name, timeout=60) as resp:
        return list(csv.DictReader(io.StringIO(resp.read().decode("utf-8-sig"))))


def normalize(headword):
    """Слово или None. Регистр сохраняется только у слов вида April, Monday."""
    word = headword.split("/")[0].strip()  # color/colour -> color
    if not re.fullmatch(r"[A-Za-z]{3,}", word):
        return None  # словосочетания, дефисы, цифры, короткие слова
    if re.fullmatch(r"[A-Z][a-z]+", word):
        return word
    if word.islower():
        return word
    return None  # аббревиатуры: DNA, HIV, DVD


def main():
    excluded = collections.Counter()
    entries = collections.defaultdict(list)  # word -> [(level, pos)]
    seen, function_only = set(), set()

    for name in FILES:
        for row in download(name):
            head = row["headword"].strip()
            word = normalize(head)
            if word is None:
                excluded["словосочетания, дефисы, аббревиатуры, короче 3 букв"] += 1
                continue
            pos = row["pos"].strip().lower()
            pos = POS_FIXES.get((word, pos), pos)
            level = row["CEFR"].strip().upper()
            if level not in LEVELS or not pos:
                raise SystemExit(f"Неожиданная строка в {name}: {row}")
            seen.add(word)
            if pos in FUNCTION_POS:
                function_only.add(word)
                continue
            entries[word].append((level, pos))

    excluded["только служебные части речи"] = len(function_only - set(entries))

    # March/march: при совпадении без учёта регистра остаётся строчный вариант.
    for word in [w for w in entries if w[0].isupper() and w.lower() in entries]:
        del entries[word]
        excluded["дубль с заглавной буквы"] += 1

    rows = []
    for word, items in entries.items():
        items.sort(key=lambda item: LEVELS.index(item[0]))  # stable: порядок источника внутри уровня
        rows.append((word, items[0][0], "/".join(dict.fromkeys(pos for _, pos in items))))
    rows.sort(key=lambda row: (row[0].lower(), row[0]))

    OUT.parent.mkdir(parents=True, exist_ok=True)
    with open(OUT, "w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(("word", "level", "pos"))
        writer.writerows(rows)

    counts = collections.Counter(level for _, level, _ in rows)
    for level in LEVELS:
        print(f"{level}: {counts[level]}")
    print(f"Всего: {len(rows)}")
    for reason, count in excluded.items():
        print(f"Исключено — {reason}: {count}")


if __name__ == "__main__":
    main()
