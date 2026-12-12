import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent / "scripts"))

from enrich import clean_ru, translate, fit, is_offensive, pick_example, pick_ipa, pick_translations  # noqa: E402


def ru(word, sense, *tags):
    return {"code": "ru", "word": word, "sense": sense, "tags": list(tags)}


class EnrichTest(unittest.TestCase):
    def test_stress_is_removed_but_letters_survive(self):
        self.assertEqual(clean_ru("неохо́тный"), "неохотный")
        self.assertEqual(clean_ru("ёлка"), "ёлка")
        self.assertEqual(clean_ru("йод"), "йод")

    def test_extra_variants_are_dropped_from_the_end(self):
        self.assertEqual(fit(["а" * 20, "б" * 20, "в" * 20]), "а" * 20 + ", " + "б" * 20)
        self.assertEqual(fit(["а" * 46]), "")

    def test_one_translation_per_sense(self):
        record = {"translations": [ru("книга", "sheets"), ru("книжка", "sheets"),
                                   ru("том", "division"), ru("книга", "division"), ru("альбом", "stamps")]}
        self.assertEqual(pick_translations([record]), ["книга", "альбом"])

    def test_stale_translations_are_skipped(self):
        record = {"translations": [ru("старьё", "thing", "archaic"), ru("ветошь", "(obsolete) thing"), ru("вещь", "item")]}
        self.assertEqual(pick_translations([record]), ["вещь"])

    def test_imperfective_goes_first(self):
        record = {"translations": [ru("забронировать", "reserve", "perfective"), ru("бронировать", "reserve", "imperfective")]}
        self.assertEqual(pick_translations([record]), ["бронировать", "забронировать"])

    def test_twins_and_slang_are_dropped(self):
        record = {"translations": [ru("учитель", "person", "masculine"), ru("учительница", "person", "feminine"), ru("преподаватель", "person")]}
        self.assertEqual(pick_translations([record]), ["учитель", "преподаватель"])
        record = {"translations": [ru("высокий", "tall thing"), ru("обкуренный", "intoxicated person")],
                  "senses": [{"glosses": ["Tall thing."]}, {"glosses": ["Intoxicated person."], "tags": ["slang"]}]}
        self.assertEqual(pick_translations([record]), ["высокий"])

    def test_widely_translated_sense_goes_first(self):
        phonetics = {"translations": [ru("фона", "speech sound")], "weights": {"speech sound": 12}}
        device = {"translations": [ru("телефон", "device")], "weights": {"device": 150}}
        self.assertEqual(pick_translations([phonetics, device]), ["телефон"])

    def test_translations_nested_in_senses_are_used(self):
        record = {"weights": {"animal": 200, "male": 30}, "translations": [ru("кобель", "male")],
                  "senses": [{"glosses": ["A mammal."], "translations": [ru("собака", "animal")]}]}
        self.assertEqual(pick_translations([record]), ["собака"])

    def test_verb_is_not_a_translation_of_a_noun(self):
        record = {"pos": "noun", "translations": [ru("кричать", "shout"), ru("крик", "shout"), ru("память", "memory", "feminine")]}
        self.assertEqual(pick_translations([record]), ["крик", "память"])

    def test_every_part_of_speech_is_translated(self):
        noun = {"pos": "noun", "translations": [ru("книга", "a")]}
        verb = {"pos": "verb", "translations": [ru("бронировать", "b")]}
        self.assertEqual(translate([verb, noun]), "бронировать, книга")
        self.assertEqual(translate([noun, {"pos": "adj"}]), "книга")

    def test_ipa_prefers_us(self):
        record = {"sounds": [{"ipa": "/uk/", "tags": ["UK"]}, {"ipa": "[x]", "tags": ["US"]}, {"ipa": "/ɹʌn/", "tags": ["US"]}]}
        self.assertEqual(pick_ipa([record]), "/rʌn/")

    def test_example_skips_quotations_and_long_texts(self):
        record = {"senses": [{"examples": [
            {"type": "quotation", "text": "They were running all day long."},
            {"type": "example", "text": "run " * 40},
            {"type": "example", "text": "No such word in here at all."},
            {"type": "example", "text": "I ran to the station."}]}],
            "forms": [{"form": "ran"}]}
        self.assertEqual(pick_example([record], "run"), "I ran to the station.")

    def test_full_sentence_is_preferred_to_fragment(self):
        record = {"senses": [{"examples": [{"type": "example", "text": "one's fair name"}]},
                             {"examples": [{"type": "example", "text": "That is not fair."}]}]}
        self.assertEqual(pick_example([record], "fair"), "That is not fair.")

    def test_rude_russian_variants_are_dropped(self):
        record = {"translations": [ru("удар", "a"), ru("трахать", "b")]}
        self.assertEqual(pick_translations([record]), ["удар"])

    def test_offensive_only_in_first_two_senses(self):
        self.assertTrue(is_offensive([{"senses": [{}, {"tags": ["derogatory"]}]}]))
        self.assertFalse(is_offensive([{"senses": [{}, {}, {"tags": ["vulgar"]}]}]))


if __name__ == "__main__":
    unittest.main()
