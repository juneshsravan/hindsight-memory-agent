
import json
import unittest

from pathlib import Path
from collections import Counter

from backend.ai import prepare_past_deals


BASE_DIR = Path(__file__).resolve().parent

DATASET_PATH = BASE_DIR / "data" / "deals.json"

with open(DATASET_PATH, "r", encoding="utf-8") as file:
    DEALS = json.load(file)


VALID_WEAKNESSES = {
    "vague_timeline",
    "no_security",
    "unclear_pricing",
    "no_support_plan",
    "no_similar_work",
    "none"
}

VALID_SOURCES = {
    "client_said",
    "ai_guess"
}


class TestDataset(unittest.TestCase):

    def test_dataset_format(self):

        self.assertIsInstance(DEALS, list)

    def test_total_deals(self):

        self.assertEqual(len(DEALS), 20)

    def test_unique_deal_ids(self):

        ids = [deal["id"] for deal in DEALS]

        self.assertEqual(
            len(ids),
            len(set(ids))
        )

    def test_expected_deal_ids(self):

        expected_ids = {
            f"deal-{number:03d}"
            for number in range(1, 21)
        }

        actual_ids = {
            deal["id"]
            for deal in DEALS
        }

        self.assertEqual(
            actual_ids,
            expected_ids
        )

    def test_required_fields(self):

        required_fields = [
            "id",
            "client",
            "proposal_text",
            "result",
            "weakness",
            "reason_source"
        ]

        for deal in DEALS:

            with self.subTest(deal=deal["id"]):

                for field in required_fields:

                    self.assertIn(field, deal)

                    self.assertIsInstance(
                        deal[field],
                        str
                    )

                    self.assertTrue(
                        deal[field].strip()
                    )

    def test_valid_results(self):

        for deal in DEALS:

            self.assertIn(
                deal["result"],
                {"won", "lost"}
            )

    def test_result_distribution(self):

        results = Counter(
            deal["result"]
            for deal in DEALS
        )

        self.assertEqual(results["lost"], 17)
        self.assertEqual(results["won"], 3)

    def test_valid_weaknesses(self):

        for deal in DEALS:

            self.assertIn(
                deal["weakness"],
                VALID_WEAKNESSES
            )

    def test_valid_sources(self):

        for deal in DEALS:

            self.assertIn(
                deal["reason_source"],
                VALID_SOURCES
            )

    def test_lost_deals_have_weaknesses(self):

        for deal in DEALS:

            if deal["result"] == "lost":

                self.assertNotEqual(
                    deal["weakness"],
                    "none"
                )

    def test_all_weaknesses_covered(self):

        lost_weaknesses = {
            deal["weakness"]
            for deal in DEALS
            if deal["result"] == "lost"
        }

        self.assertEqual(
            lost_weaknesses,
            VALID_WEAKNESSES - {"none"}
        )

    def test_memory_zero(self):

        result = prepare_past_deals(
            DEALS,
            0
        )

        self.assertEqual(result, [])

    def test_memory_five(self):

        result = prepare_past_deals(
            DEALS[:5],
            5
        )

        self.assertEqual(len(result), 5)

    def test_memory_twenty(self):

        result = prepare_past_deals(
            DEALS,
            20
        )

        self.assertEqual(len(result), 20)

    def test_memory_five_expected_ids(self):

        expected_ids = [
            f"deal-{number:03d}"
            for number in range(1, 6)
        ]

        actual_ids = [
            deal["id"]
            for deal in DEALS[:5]
        ]

        self.assertEqual(
            actual_ids,
            expected_ids
        )

    def test_both_feedback_sources_exist(self):

        sources = {
            deal["reason_source"]
            for deal in DEALS
        }

        self.assertEqual(
            sources,
            VALID_SOURCES
        )

    def test_memory_growth(self):

        first_five = {
            deal["weakness"]
            for deal in DEALS[:5]
            if deal["result"] == "lost"
        }

        all_twenty = {
            deal["weakness"]
            for deal in DEALS
            if deal["result"] == "lost"
        }

        self.assertTrue(
            first_five.issubset(all_twenty)
        )

        self.assertGreater(
            len(all_twenty),
            len(first_five)
        )


def print_dataset_summary():

    print("\n" + "=" * 60)
    print("DEALSCAR DATASET SUMMARY")
    print("=" * 60)

    print(f"Total deals: {len(DEALS)}")

    print("\nDeal outcomes:")

    results = Counter(
        deal["result"]
        for deal in DEALS
    )

    for result, count in results.items():

        print(f"  {result}: {count}")

    print("\nWeakness distribution:")

    weaknesses = Counter(
        deal["weakness"]
        for deal in DEALS
    )

    for weakness, count in weaknesses.items():

        print(f"  {weakness}: {count}")

    print("\nFeedback sources:")

    sources = Counter(
        deal.get("reason_source", "missing")
        for deal in DEALS
    )

    for source, count in sources.items():

        print(f"  {source}: {count}")

    print("\nMemory level comparison:")

    for level in [0, 5, 20]:

        selected_deals = DEALS[:level]

        covered = {
            deal["weakness"]
            for deal in selected_deals
            if deal["result"] == "lost"
        }

        print(
            f"  Memory {level}: "
            f"{len(selected_deals)} deals, "
            f"{len(covered)} historical weaknesses"
        )

    print("=" * 60)


if __name__ == "__main__":

    print_dataset_summary()

    unittest.main(verbosity=2)

