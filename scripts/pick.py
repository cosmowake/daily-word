#!/usr/bin/env python3
"""Пишет слово дня в docs/today/<level>.json и docs/today/all.json."""
import json
from datetime import datetime
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

from wordofday import pick

BASE = "https://cosmowake.github.io/daily-word/"
DOCS = Path(__file__).resolve().parent.parent / "docs"
TIMEZONE = ZoneInfo("Europe/Bucharest")


def build(entry, level, day):
    return {
        "date": day.isoformat(),
        "level": entry["level"],
        "en": entry["en"],
        "ru": entry["ru"],
        # Пустая строка, а не отсутствие ключа: так проще в KWGT и «Командах».
        "ipa": entry.get("ipa", ""),
        "pos": entry.get("pos", ""),
        "ex": entry.get("ex", ""),
        "speak": f"{BASE}speak.html?w={quote(entry['en'], safe='')}&l={level}",
    }


def write(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")


def main():
    day = datetime.now(TIMEZONE).date()
    today = DOCS / "today"
    today.mkdir(parents=True, exist_ok=True)
    words = {}
    for path in sorted((DOCS / "dict").glob("*.json")):
        level = path.stem
        words[level] = build(pick(json.loads(path.read_text(encoding="utf-8")), day), level, day)
        write(today / f"{level}.json", words[level])
        print(f"{day} {level}: {words[level]['en']} — {words[level]['ru']}")
    if not words:
        raise SystemExit("В docs/dict нет ни одного словаря")
    write(today / "all.json", {"date": day.isoformat(), "words": words})


if __name__ == "__main__":
    main()
