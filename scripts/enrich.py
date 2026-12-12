#!/usr/bin/env python3
"""Строит docs/dict/<level>.json из data/words.csv и дампа Викисловаря (офлайн).

Порядок источников: data/manual_translations.csv -> Викисловарь.
В manual_translations.csv (word,ru,example): ru = "-" исключает слово,
example = "-" убирает пример, пустые поля оставляют данные Викисловаря.

Первый проход по дампу занимает пару минут; отобранные записи кэшируются в data/raw/,
поэтому после правки переводов пересборка идёт секунды.
"""
import collections
import csv
import gzip
import hashlib
import json
import re
import sys
import unicodedata
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
WORDS = ROOT / "data" / "words.csv"
MANUAL = ROOT / "data" / "manual_translations.csv"
MISSING = ROOT / "data" / "missing.txt"
DUMP = ROOT / "data" / "raw" / "kaikki-english.jsonl.gz"
CACHE = ROOT / "data" / "raw" / "subset.jsonl"
DICT = ROOT / "docs" / "dict"

LEVELS = ("A1", "A2", "B1", "B2", "C1", "C2")
MAX_RU = 45
MIN_EX, MAX_EX = 15, 90
MAX_VARIANTS = 3
MIN_WEIGHT = 0.4  # второстепенные значения: не меньше этой доли от веса главного
EXAMPLE_SENSES = 5  # глубже по списку значений идут редкие

# Часть речи в words.csv -> в wiktextract.
POS_MAP = {
    "adjective": {"adj"}, "adverb": {"adv"}, "preposition": {"prep"},
    "conjunction": {"conj"}, "interjection": {"intj"},
    "noun": {"noun", "name"}, "verb": {"verb"},
}
STALE = {"obsolete", "archaic", "rare", "dated", "historical"}
OFFENSIVE = {"vulgar", "offensive", "derogatory", "slur", "ethnic", "ethnic-slur"}
MARGINAL = {"slang", "informal", "colloquial", "nautical", "figuratively", "euphemistic", "regional", "dialectal",
            "British", "Australia", "Scotland", "Ireland", "India"} | STALE | OFFENSIVE
STALE_SENSE = re.compile(r"\b(obsolete|archaic|dated|rare)\b", re.I)
RUDE_EXAMPLE = re.compile(
    r"\b(fuck\w*|shit\w*|bitch\w*|cunt\w*|cock|dick|penis|vagina|porn\w*|rape[ds]?|raping|whore\w*|"
    r"slut\w*|bastard\w*|arse\w*|ass|asshole\w*|sex|sexual\w*|masturbat\w*|nigg\w*|faggot\w*|orgasm\w*|"
    r"boobs?|tits?|suicide|nazis?|hitler)\b", re.I)


# Брань в русских вариантах: пометки английской статьи её не отмечают.
RUDE_RU = re.compile(r"\b(ху[йеяё]\w*|пизд\w*|[её]бат\w*|бля\w*|трах\w*|жоп\w*|говн\w*|дерьм\w*|хер|п?иписька|"
                     r"писька|стерва|сука|шлюха|параша|ублюдок|лох|баба|обкуренн\w*)\b", re.I)


def clean_ru(text):
    """Убирает ударения и пометки в скобках; й и ё не трогает."""
    text = unicodedata.normalize("NFC", text.replace("́", "").replace("̀", ""))
    text = re.sub(r"\s*[(\[][^)\]]*[)\]]", "", text)
    return re.sub(r"\s+", " ", text).strip(" ,;.—-")


def is_russian(text):
    return bool(re.fullmatch(r"[А-Яа-яЁё][А-Яа-яЁё \-]*", text))


def fit(variants, limit=MAX_RU):
    """Склеивает варианты, убирая лишние с конца. Пустая строка — не влез и первый."""
    variants = list(variants)
    while variants and len(", ".join(variants)) > limit:
        variants.pop()
    return ", ".join(variants)


def words_of(text):
    return {w for w in re.findall(r"[a-z]+", text.lower()) if len(w) > 3}


def is_marginal(record, gloss):
    """Значение из таблицы переводов соответствует жаргонному/специальному значению статьи."""
    for sense in record.get("senses", []):
        if any(item.get("sense") == gloss for item in sense.get("translations", [])):
            return bool(MARGINAL & set(sense.get("tags", [])))
    target = words_of(gloss)
    best, score = None, 0
    for sense in record.get("senses", []):
        common = len(target & words_of(" ".join(sense.get("glosses", []))))
        if common > score:
            best, score = sense, common
    return best is not None and bool(MARGINAL & set(best.get("tags", [])))


def all_translations(record):
    """Переводы лежат и в самой записи, и внутри значений (senses[].translations)."""
    for item in record.get("translations", []):
        yield item
    for sense in record.get("senses", []):
        for item in sense.get("translations", []):
            yield dict(item, sense=item.get("sense") or " ".join(sense.get("glosses", [])))


def translation_groups(record):
    """Переводы записи по значениям, в порядке появления: [(значение, {слово: теги})]."""
    groups = collections.OrderedDict()
    for item in all_translations(record):
        if "ru" not in (item.get("code"), item.get("lang_code")):
            continue
        sense, tags = item.get("sense", ""), set(item.get("tags", []))
        if (STALE | OFFENSIVE | {"slang"}) & tags or STALE_SENSE.search(sense):
            continue
        word = clean_ru(item.get("word", ""))
        if not is_russian(word) or RUDE_RU.search(word) or wrong_shape(word, tags, record.get("pos")):
            continue
        groups.setdefault(sense, {}).setdefault(word, tags)
    return list(groups.items())


def wrong_shape(word, tags, pos):
    """Инфинитив в переводе существительного или прилагательного (afraid -> бояться)."""
    if pos not in ("noun", "adj") or {"feminine", "masculine"} & tags:
        return False
    return bool(re.search(r"([аяеиоу]ть|ться|чь|ти)$", word.split()[0]))


def is_twin(one, other):
    """Однокоренная пара, которая ничего не добавляет: учитель/учительница, отменять/отменить."""
    one, other = one.lower(), other.lower()
    common = 0
    for left, right in zip(one, other):
        if left != right:
            break
        common += 1
    return common >= 5 or common >= 0.6 * min(len(one), len(other))


def pick_translations(records):
    """До трёх переводов из разных значений, от основных к второстепенным.

    Важность значения — число языков, на которые оно переведено в Викисловаре.
    Так phone — это телефон, а не фона, даже если фонетика стоит в статье первой.
    """
    senses = []  # (вес, варианты перевода)
    for record in records:
        for sense, group in translation_groups(record):
            weight = record.get("weights", {}).get(sense, 1)
            if is_marginal(record, sense):
                weight *= 0.3
            # Несовершенный вид — словарная форма; в остальном порядок Викисловаря.
            variants = sorted(group, key=lambda w: "perfective" in group[w] and "imperfective" not in group[w])
            senses.append((weight, variants))
    if not senses:
        return []
    senses.sort(key=lambda item: -item[0])
    top, main = senses[0]
    chosen = [main[0]]
    rest = [variants for weight, variants in senses[1:] if weight >= MIN_WEIGHT * top]
    limit = MAX_VARIANTS
    if not rest:
        rest, limit = [[word] for word in main[1:]], 2
    for variants in rest:
        if len(chosen) == limit:
            break
        # Значение уже покрыто выбранным словом, либо это описание, а не перевод.
        if set(variants) & set(chosen) or (" " in variants[0] and " " not in chosen[0]):
            continue
        if not any(is_twin(variants[0], word) for word in chosen):
            chosen.append(variants[0])
    return chosen


def pick_ipa(records):
    sounds = [s for r in records for s in r.get("sounds", []) if s.get("ipa", "").startswith("/")]
    for wanted in ({"US", "General-American"}, {"Received-Pronunciation", "UK"}, None):
        for sound in sounds:
            if wanted is None or wanted & set(sound.get("tags", [])):
                return sound["ipa"].replace("ɹ", "r")
    return ""


def has_word(text, word, forms=()):
    stem = re.escape(word[:-1] if len(word) > 4 and word[-1] in "ey" else word)
    if re.search(rf"\b{stem}", text, re.I):
        return True
    tokens = set(re.findall(r"[a-z]+", text.lower()))
    return any(form.lower() in tokens for form in forms)


def pick_example(records, word):
    """Первое подходящее полное предложение, а если таких нет — первый подходящий фрагмент."""
    fragment = ""
    for record in records:
        forms = [f["form"] for f in record.get("forms", []) if " " not in f.get("form", " ")]
        for sense in record.get("senses", [])[:EXAMPLE_SENSES]:
            if (STALE | OFFENSIVE) & set(sense.get("tags", [])):
                continue
            for example in sense.get("examples", []):
                text = re.sub(r"\s+", " ", example.get("text", "")).strip()
                if example.get("type") != "example" or "ref" in example:
                    continue
                if (STALE | {"quotation"}) & set(example.get("tags", [])):
                    continue
                if not MIN_EX <= len(text) <= MAX_EX or not has_word(text, word, forms) or RUDE_EXAMPLE.search(text):
                    continue
                if re.match(r"[\"'“‘]?[A-Z].*[.!?][\"'”’]?$", text):
                    return text
                fragment = fragment or text
    return fragment


def is_offensive(records):
    senses = [s for r in records for s in r.get("senses", []) if "form-of" not in s.get("tags", [])]
    return any(OFFENSIVE & set(s.get("tags", [])) for s in senses[:2])


def scan_dump(words, label):
    found = []
    with gzip.open(DUMP, "rt", encoding="utf-8") as file:
        for number, line in enumerate(file, 1):
            if number % 100000 == 0:
                print(f"\r{label}: {number} записей, найдено {len(found)}", end="", flush=True)
            record = json.loads(line)
            if record.get("lang_code") == "en" and record.get("word") in words:
                found.append(slim(record))
    print(f"\r{label}: {number} записей, найдено {len(found)}")
    return found


def slim(record):
    """Оставляет только то, что нужно сборке, чтобы кэш был небольшим."""
    def russian(items):
        return [t for t in items if "ru" in (t.get("code"), t.get("lang_code"))]
    keep = {key: record[key] for key in ("word", "pos", "sounds", "forms") if key in record}
    keep["translations"] = russian(record.get("translations", []))
    # На сколько языков переведено значение — признак того, насколько оно основное.
    languages = collections.defaultdict(set)
    for item in all_translations(record):
        languages[item.get("sense", "")].add(item.get("lang_code") or item.get("code"))
    keep["weights"] = {sense: len(codes) for sense, codes in languages.items()}
    keep["senses"] = [
        {**{k: s[k] for k in ("glosses", "tags", "examples", "alt_of", "form_of") if k in s},
         "translations": russian(s.get("translations", []))}
        for s in record.get("senses", [])
    ]
    return keep


def alternatives(records):
    """Слова, на которые ссылается статья-вариант (adviser -> advisor)."""
    return [target["word"] for r in records for s in r.get("senses", [])[:2]
            for target in s.get("alt_of", []) if target.get("word")]


def load_records(words):
    """word -> записи Викисловаря (с кэшем отобранного подмножества)."""
    stat = DUMP.stat()
    key = hashlib.sha256(f"v3 {stat.st_size} {stat.st_mtime_ns} {sorted(words)}".encode()).hexdigest()
    lines = []
    if CACHE.exists():
        with open(CACHE, encoding="utf-8") as file:
            if file.readline().strip() == key:
                lines = [json.loads(line) for line in file]
    if not lines:
        lines = scan_dump(words, "Проход 1")
        grouped = group_by_word(lines)
        extra = {alt for word in words for alt in alternatives(grouped.get(word, []))} - set(words)
        lines += scan_dump(extra, "Проход 2 (варианты написания)")
        with open(CACHE, "w", encoding="utf-8") as file:
            file.write(key + "\n")
            file.writelines(json.dumps(line, ensure_ascii=False) + "\n" for line in lines)
    return group_by_word(lines)


def group_by_word(records):
    grouped = collections.defaultdict(list)
    for record in records:
        grouped[record["word"]].append(record)
    return grouped


def ordered(records, pos):
    """Записи нужных частей речи в порядке words.csv: первой — та, что дала уровень."""
    return [r for name in pos.split("/") for r in records if r["pos"] in POS_MAP.get(name, {name})]


def translate(candidates):
    """Перевод для плашки вида «noun/verb»: основной вариант от каждой части речи (run — бег, бегать).

    Если часть речи одна — до трёх значений, если две — два от первой и одно от второй.
    """
    by_pos = collections.OrderedDict()
    for record in candidates:
        by_pos.setdefault(record["pos"], []).append(record)
    found = [variants for variants in map(pick_translations, by_pos.values()) if variants]
    if not found:
        return ""
    if len(found) == 1:
        return fit(found[0])
    first = found[0][:2] if len(found) == 2 else found[0][:1]
    others = [variants[0] for variants in found[1:MAX_VARIANTS]]
    result = list(dict.fromkeys(first + others))
    # Не влезает — жертвуем вторым значением, а не второй частью речи.
    if len(", ".join(result)) > MAX_RU:
        result = list(dict.fromkeys(first[:1] + others))
    return fit(result)


def load_manual():
    if not MANUAL.exists():
        return {}
    with open(MANUAL, encoding="utf-8", newline="") as file:
        return {row["word"].strip(): row for row in csv.DictReader(file)}


def main():
    if not DUMP.exists():
        sys.exit("Нет дампа. Сначала запусти scripts/download_wiktionary.py")
    with open(WORDS, encoding="utf-8", newline="") as file:
        words = {row["word"]: row for row in csv.DictReader(file)}
    manual = load_manual()
    unknown = sorted(set(manual) - set(words))
    if unknown:
        print("Внимание: в manual_translations.csv есть слова не из списка:", ", ".join(unknown))
    records = load_records(set(words))

    result = {level: [] for level in LEVELS}
    stats = {level: collections.Counter() for level in LEVELS}
    missing, excluded = [], []

    for word, row in words.items():
        level, pos = row["level"], row["pos"]
        own = ordered(records.get(word, []), pos)
        linked = [r for alt in alternatives(records.get(word, [])) for r in ordered(records.get(alt, []), pos)]
        fix = manual.get(word, {})
        ru_fix, ex_fix = (fix.get("ru") or "").strip(), (fix.get("example") or "").strip()

        if ru_fix == "-" or (not ru_fix and is_offensive(own)):
            excluded.append(word)
            stats[level]["excluded"] += 1
            continue

        stats[level]["total"] += 1
        ru = ru_fix or translate(own) or translate(linked)
        if not ru:
            missing.append(f"{word},{level},{pos}")
            stats[level]["no_ru"] += 1
            continue

        entry = {"en": word, "level": level, "pos": pos, "ru": ru}
        ipa = pick_ipa(own) or pick_ipa(records.get(word, [])) or pick_ipa(linked)
        example = "" if ex_fix == "-" else ex_fix or pick_example(own, word)
        if ipa:
            entry["ipa"] = ipa
        else:
            stats[level]["no_ipa"] += 1
        if example:
            entry["ex"] = example
        else:
            stats[level]["no_ex"] += 1
        entry["src"] = "manual" if ru_fix else "wiktionary"
        result[level].append(entry)

    DICT.mkdir(parents=True, exist_ok=True)
    for level, entries in result.items():
        entries.sort(key=lambda entry: entry["en"])
        body = ",\n".join(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) for entry in entries)
        (DICT / f"{level.lower()}.json").write_text(f"[\n{body}\n]\n", encoding="utf-8")
    MISSING.write_text("".join(line + "\n" for line in missing), encoding="utf-8")

    print(f"{'':6}{'слов':>7}{'без перевода':>14}{'без IPA':>9}{'без примера':>13}{'исключено':>11}")
    for level in LEVELS:
        s = stats[level]
        print(f"{level:6}{s['total']:7}{s['no_ru']:14}{s['no_ipa']:9}{s['no_ex']:13}{s['excluded']:11}")
    print("Исключены:", ", ".join(excluded) or "—")


if __name__ == "__main__":
    main()
