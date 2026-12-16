# Слово дня

Новое английское слово каждые 6 часов, с транскрипцией и уровнем CEFR (A1–C2) — на домашнем экране iPhone и Android, на экране
блокировки iPhone и [на сайте](https://cosmowake.github.io/daily-word/).

Слово меняется в 00:00, 06:00, 12:00 и 18:00. Перевод скрыт: попробуй вспомнить его сам, а потом открой перевод и пример
кнопкой «Показать перевод». Сами они не откроются.

## Как это работает

```
data/words.csv ──► scripts/enrich.py ──► docs/dict/a1…c2.json ──► виджет iPhone (сам вычисляет слово)
                    ▲ Викисловарь                │
                                                 ▼
                              scripts/pick.py (GitHub Actions, каждые 6 часов)
                                                 │
                                                 ▼
                                    docs/today/*.json ──► сайт, KWGT, озвучка
```

Серверов, ключей и платных сервисов нет: всё раздаётся через GitHub Pages. В словаре 8270 слов.

Слово считается по дате и часу одинаково в Python и в виджете, поэтому на всех устройствах оно одно.
Каждое слово уровня выпадает ровно один раз за круг: A1 — примерно за 8 месяцев, B2 — за полтора года.

## Установка

### Один раз, для репозитория
1. **Settings → Pages → Build and deployment → Source: GitHub Actions.**
   Не «Deploy from a branch»: иначе слова для озвучки и Android не будут обновляться.
2. **Actions → daily → Run workflow.** Через минуту откроется <https://cosmowake.github.io/daily-word/>.

### iPhone
1. Установи бесплатное приложение [Scriptable](https://apps.apple.com/app/scriptable/id1405459188).
2. В Scriptable нажми **«+»**, вставь содержимое [`daily-word.js`](widgets/scriptable/daily-word.js) и назови скрипт
   «Слово дня».
3. Нажми ▶ — появится превью. При первом запуске нужен интернет: скачается словарь.
4. Добавь на домашний экран виджет **Scriptable** (маленький или средний). Долгое нажатие → «Изменить виджет»:
   - **Script** — «Слово дня»;
   - **Parameter** — уровень: `a1`, `a2`, `b1`, `b2`, `c1` или `c2` (без него будет B1).
5. Экран блокировки: долгое нажатие → «Настроить» → добавь виджет Scriptable и так же укажи Script и Parameter.
6. Озвучка по нажатию — [инструкция для «Команд»](widgets/shortcuts/README.md).

### Android
[Инструкция для KWGT](widgets/kwgt/README.md).

## Что стоит знать
- **iOS обновляет виджеты, когда сочтёт нужным.** Скрипт просит обновление точно по часам, но новое слово может появиться чуть позже.
  Кнопка «Показать перевод» срабатывает сразу.
- **Кнопка есть только у среднего виджета.** У маленького и на экране блокировки перевод появится после нажатия кнопки на
  среднем виджете того же уровня. Ещё можно нажать на сам виджет: откроется карточка с переводом.
- **Озвучка и Android могут ненадолго отстать.** Они ждут, пока GitHub опубликует новое слово: обычно это минуты после
  смены, но при нагрузке бывает и дольше. Виджет iPhone и сайт считают слово сами.
- **После изменения словаря текущее слово сдвигается:** меняется количество слов. iPhone хранит словарь до 7 дней, поэтому до
  недели он может показывать не то слово, что сайт и Android.
- **Если GitHub приостановит расписание** (придёт письмо), включи его снова: Actions → daily → Enable workflow. Виджет
  iPhone от этого не зависит.

## Разработка

Нужны Python 3.9+ и, для проверки виджета, Node.js. Сторонних библиотек нет.

### Изменить расписание
Слово меняется каждые `SLOT_HOURS` часов. `SLOT_HOURS` должен совпадать в
`scripts/wordofday.py`, `widgets/scriptable/daily-word.js` и `docs/index.html`, а часы запуска — в
`.github/workflows/daily.yml`.

### Исправить перевод или пример
1. Добавь строку в [`data/manual_translations.csv`](data/manual_translations.csv): `слово,перевод,пример`.
   Перевод — до 45 символов, пример — до 90. Пустое поле оставляет данные Викисловаря, `-` вместо перевода убирает
   слово, `-` вместо примера — пример.
2. Запусти `python3 scripts/enrich.py` и `python3 scripts/validate.py`.

Для `enrich.py` нужен дамп Викисловаря, см. ниже. Первый запуск занимает несколько минут, следующие — секунды.

### Собрать словарь с нуля
```sh
python3 scripts/build_wordlist.py        # список слов с уровнями
python3 scripts/download_wiktionary.py   # дамп, около 530 МБ, в git не попадает
python3 scripts/enrich.py                # docs/dict/*.json и отчёт
python3 scripts/validate.py              # проверка
```

### Тесты
```sh
python3 -m unittest discover tests
node --test tests/widget.test.js
```

## Источники и лицензии

- **Переводы, транскрипции и примеры** — [Wiktionary](https://en.wiktionary.org/), лицензия
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.ru), извлечено с помощью
  [wiktextract](https://github.com/tatuylonen/wiktextract) и взято с [kaikki.org](https://kaikki.org/dictionary/English/)
  (данные от 30 октября 2026 года, дамп Викисловаря от 1 октября 2026 года). Изменения: отобраны и сокращены варианты
  перевода, убраны ударения, `ɹ` в транскрипции заменён на `r`. Записи с `"src": "manual"` переведены вручную.
- **Уровни A1–B2** — The CEFR-J Wordlist Version 1.5. Compiled by Yukio Tono, Tokyo University of Foreign Studies.
  Retrieved from <http://www.cefr-j.org/download.html>. Авторские права принадлежат Tono Laboratory, TUFS; данные можно
  использовать бесплатно, в том числе в коммерческих целях, при указании источника.
- **Уровни C1–C2** — Octanove Vocabulary Profile C1/C2 (ver 1.0), [Octanove Labs](http://www.octanove.com/), лицензия
  [CC BY-SA 4.0](https://creativecommons.org/licenses/by-sa/4.0/deed.ru).
- Оба списка получены через [openlanguageprofiles/olp-en-cefrj](https://github.com/openlanguageprofiles/olp-en-cefrj).

Словарь в `docs/dict/` и `docs/today/`, а также `data/manual_translations.csv` распространяются на условиях
**CC BY-SA 4.0**. Для уровней A1–B2 в `data/words.csv` действуют условия CEFR-J, указанные выше.
