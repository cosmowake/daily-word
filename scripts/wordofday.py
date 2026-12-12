"""Общая формула: какое слово показывать. Та же формула — в widgets/scriptable/daily-word.js.

Слово меняется каждые SLOT_HOURS часов: в 00:00, 06:00, 12:00 и 18:00 местного времени.
Менять формулу можно только одновременно здесь и в виджете, иначе на устройствах будут разные слова.
"""

SLOT_HOURS = 6  # делитель 24


def slot_number(moment):
    """Порядковый номер шестичасового отрезка."""
    return moment.toordinal() * (24 // SLOT_HOURS) + moment.hour // SLOT_HOURS


def index_for(moment, length):
    if length < 1:
        raise ValueError("Пустой список слов")
    prime = 7919 if length % 7919 != 0 else 7907
    return (slot_number(moment) * prime) % length


def pick(pool, moment):
    return pool[index_for(moment, len(pool))]
