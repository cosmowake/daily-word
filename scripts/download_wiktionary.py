#!/usr/bin/env python3
"""Скачивает английский раздел Викисловаря (wiktextract, kaikki.org) в data/raw/.

Файл сжат (~530 МБ) и не распаковывается: enrich.py читает его потоково.
Прерванная загрузка продолжается с того же места. Готовый файл повторно не качается.
"""
import json
import sys
import urllib.error
import urllib.request
from pathlib import Path

# Ссылка со страницы https://kaikki.org/dictionary/English/
URL = "https://kaikki.org/dictionary/English/kaikki.org-dictionary-English.jsonl.gz"
RAW = Path(__file__).resolve().parent.parent / "data" / "raw"
TARGET = RAW / "kaikki-english.jsonl.gz"
META = RAW / "kaikki-english.meta.json"
CHUNK = 1 << 20


def request(**headers):
    return urllib.request.Request(URL, headers={"User-Agent": "daily-word", **headers})


def main():
    if TARGET.exists():
        print(f"Уже скачан: {TARGET} ({TARGET.stat().st_size / 1e6:.0f} МБ)")
        return
    RAW.mkdir(parents=True, exist_ok=True)

    with urllib.request.urlopen(request(), timeout=60) as head:
        total = int(head.headers["Content-Length"])
        etag = head.headers.get("ETag", "")
        modified = head.headers.get("Last-Modified", "")

    part = TARGET.with_suffix(".part")
    part_tag = TARGET.with_suffix(".part.etag")
    # Докачивать можно только ту же самую версию файла.
    if part.exists() and (not part_tag.exists() or part_tag.read_text() != etag):
        part.unlink()
    part_tag.write_text(etag)

    done = part.stat().st_size if part.exists() else 0
    if done < total:
        with urllib.request.urlopen(request(Range=f"bytes={done}-"), timeout=60) as resp:
            if resp.status != 206:
                done = 0
            with open(part, "ab" if done else "wb") as out:
                shown = -1
                while True:
                    chunk = resp.read(CHUNK)
                    if not chunk:
                        break
                    out.write(chunk)
                    done += len(chunk)
                    percent = done * 100 // total
                    if percent != shown:
                        shown = percent
                        print(f"\r{percent:3d}%  {done / 1e6:.0f} / {total / 1e6:.0f} МБ", end="", flush=True)
        print()

    if done != total:
        sys.exit(f"Загрузка оборвалась ({done} из {total} байт). Запусти скрипт ещё раз — он продолжит.")

    META.write_text(json.dumps({"url": URL, "last_modified": modified}, indent=2) + "\n")
    part.rename(TARGET)
    part_tag.unlink()
    print(f"Готово: {TARGET} (дамп от {modified})")


if __name__ == "__main__":
    try:
        main()
    except (urllib.error.URLError, TimeoutError) as error:
        sys.exit(f"Ошибка сети: {error}. Запусти скрипт ещё раз — он продолжит.")
