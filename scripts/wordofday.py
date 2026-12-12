"""Общая формула слова дня. Та же формула — в widgets/scriptable/daily-word.js.

Не менять: иначе на разных устройствах будут разные слова.
"""


def index_for(day, length):
    if length < 1:
        raise ValueError("Пустой список слов")
    prime = 7919 if length % 7919 != 0 else 7907
    return (day.toordinal() * prime) % length


def pick(pool, day):
    return pool[index_for(day, len(pool))]
