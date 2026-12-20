import unittest
from unittest.mock import patch
from server import validate_question, generate_question

SOURCE = "У Python тип int використовується для цілих чисел."
VALID = {"question": "Який тип використовується для цілих чисел?", "answer": "int",
         "distractors": ["float", "str", "bool"]}

class ValidationTests(unittest.TestCase):
    def test_valid(self):
        self.assertEqual(validate_question(VALID, SOURCE)["answer"], "int")
    def test_duplicate_options(self):
        with self.assertRaises(ValueError):
            validate_question({**VALID, "distractors": ["float", "str", "float"]}, SOURCE)
    def test_wrong_source(self):
        with self.assertRaises(ValueError):
            validate_question({**VALID, "answer": "git status"}, SOURCE)
    def test_placeholder(self):
        with self.assertRaises(ValueError):
            validate_question({**VALID, "distractors": ["Варіант 1", "str", "float"]}, SOURCE)
    def test_missing_fields(self):
        with self.assertRaises(ValueError):
            validate_question({"question": "Що?"}, SOURCE)
    def test_retry(self):
        with patch("server.call_model", side_effect=[ValueError("bad"), VALID]) as call:
            self.assertEqual(generate_question(SOURCE, "basic"), VALID)
            self.assertEqual(call.call_count, 2)
    def test_retry_exhausted(self):
        with patch("server.call_model", side_effect=ValueError("bad")):
            with self.assertRaises(ValueError):
                generate_question(SOURCE, "basic")

if __name__ == "__main__":
    unittest.main()
