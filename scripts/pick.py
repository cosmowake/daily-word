#!/usr/bin/env python3
"""Пишет текущее слово в docs/today/<level>.json и docs/today/all.json.

В all.json есть и расписание на сегодня и завтра: сайт берёт из него слово по местному времени
и не ждёт, пока GitHub Actions опубликует новое.
"""
import json
from datetime import datetime, time, timedelta
from pathlib import Path
from urllib.parse import quote
from zoneinfo import ZoneInfo

from wordofday import SLOT_HOURS, pick

BASE = "https://cosmowake.github.io/daily-word/"
DOCS = Path(__file__).resolve().parent.parent / "docs"
TIMEZONE = ZoneInfo("Europe/Bucharest")


def build(entry, level, moment):
    return {
        "date": moment.date().isoformat(),
        "hour": moment.hour // SLOT_HOURS * SLOT_HOURS,  # с какого часа показывается слово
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


def schedule(pools, day):
    """{"2026-12-12T06": {"a1": {...}, ...}} на два дня вперёд."""
    result = {}
    for hours in range(0, 48, SLOT_HOURS):
        moment = datetime.combine(day, time()) + timedelta(hours=hours)
        result[f"{moment:%Y-%m-%dT%H}"] = {
            level: build(pick(pool, moment), level, moment) for level, pool in pools.items()
        }
    return result


def main():
    now = datetime.now(TIMEZONE)
    pools = {
        path.stem: json.loads(path.read_text(encoding="utf-8"))
        for path in sorted((DOCS / "dict").glob("*.json"))
    }
    if not pools:
        raise SystemExit("В docs/dict нет ни одного словаря")
    today = DOCS / "today"
    today.mkdir(parents=True, exist_ok=True)
    words = {level: build(pick(pool, now), level, now) for level, pool in pools.items()}
    for level, word in words.items():
        write(today / f"{level}.json", word)
        print(f"{word['date']} {word['hour']:02}:00 {level}: {word['en']} — {word['ru']}")
    write(today / "all.json", {"words": words, "schedule": schedule(pools, now.date())})


if __name__ == "__main__":
    main()
