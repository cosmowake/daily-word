#!/usr/bin/env python3
"""Проверяет docs/dict/*.json. Код возврата 1 и список ошибок, если что-то не так."""
import json
import sys
from pathlib import Path

DICT = Path(__file__).resolve().parent.parent / "docs" / "dict"
LEVELS = ("a1", "a2", "b1", "b2", "c1", "c2")
MAX_RU, MAX_EX = 45, 90


def check(folder):
    errors, seen, counts = [], {}, {}
    for level in LEVELS:
        name = f"{level}.json"
        path = folder / name
        if not path.exists():
            errors.append(f"{name}: файла нет")
            continue
        try:
            entries = json.loads(path.read_text(encoding="utf-8"))
        except ValueError as error:
            errors.append(f"{name}: невалидный JSON — {error}")
            continue
        if not isinstance(entries, list) or not entries:
            errors.append(f"{name}: уровень пуст или не является массивом")
            continue
        counts[level] = len(entries)
        for number, entry in enumerate(entries, 1):
            if not isinstance(entry, dict):
                errors.append(f"{name}, запись {number}: не объект")
                continue
            where = f"{name}, запись {number} ({entry.get('en', '?')})"
            for key in ("en", "ru", "level"):
                if not str(entry.get(key, "")).strip():
                    errors.append(f"{where}: нет поля {key}")
            if entry.get("level") != level.upper():
                errors.append(f"{where}: level = {entry.get('level')}, а файл — {level.upper()}")
            if len(entry.get("ru", "")) > MAX_RU:
                errors.append(f"{where}: ru длиннее {MAX_RU} символов")
            if len(entry.get("ex", "")) > MAX_EX:
                errors.append(f"{where}: ex длиннее {MAX_EX} символов")
            word = str(entry.get("en", "")).lower()
            if word in seen:
                errors.append(f"{where}: слово уже есть в {seen[word]}")
            elif word:
                seen[word] = name
        if [e.get("en") for e in entries if isinstance(e, dict)] != sorted(e.get("en", "") for e in entries if isinstance(e, dict)):
            errors.append(f"{name}: записи не отсортированы по en — слово дня будет другим")
    return errors, counts


def main():
    errors, counts = check(DICT)
    if errors:
        print("\n".join(errors[:50]))
        if len(errors) > 50:
            print(f"… и ещё {len(errors) - 50}")
        sys.exit(f"Ошибок: {len(errors)}")
    print("Словарь в порядке:", ", ".join(f"{level.upper()} — {count}" for level, count in counts.items()))


if __name__ == "__main__":
    main()
