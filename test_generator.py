import random
import unittest
from question_paper_generator import (GenerationError, load_bank, load_config, generate_paper,
                                      paper_questions, coverage)

BANK = load_bank("question_bank.csv")
CONFIG = load_config("config.json")


class TestGenerator(unittest.TestCase):
    def test_total_marks_match(self):
        p = generate_paper(BANK, CONFIG, random.Random(1))
        self.assertEqual(sum(q["marks"] for q in paper_questions(p)), CONFIG["total_marks"])

    def test_no_duplicate_questions(self):
        ids = [q["id"] for q in paper_questions(generate_paper(BANK, CONFIG, random.Random(2)))]
        self.assertEqual(len(ids), len(set(ids)))

    def test_all_units_covered(self):
        for seed in range(30):
            p = generate_paper(BANK, CONFIG, random.Random(seed))
            self.assertTrue(all(v > 0 for v in coverage(p, BANK)["units"].values()), f"seed {seed}")

    def test_same_seed_same_paper(self):
        a = [q["id"] for q in paper_questions(generate_paper(BANK, CONFIG, random.Random(5)))]
        b = [q["id"] for q in paper_questions(generate_paper(BANK, CONFIG, random.Random(5)))]
        self.assertEqual(a, b)

    def test_sets_do_not_overlap_when_bank_is_large_enough(self):
        used = set()
        for i in range(3):
            p = generate_paper(BANK, CONFIG, random.Random(i), used)
            ids = {q["id"] for q in paper_questions(p)}
            self.assertFalse(ids & used)
            used |= ids

    def test_error_when_bank_too_small(self):
        with self.assertRaises(GenerationError):
            generate_paper(BANK[:5], CONFIG, random.Random(0))


if __name__ == "__main__":
    unittest.main()
