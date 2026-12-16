
import json
import unittest
import re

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

REQUIRED_FIELDS = {
    "id",
    "client",
    "industry",
    "proposal_text",
    "result",
    "weakness",
    "reason",
    "reason_source"
}


EXPECTED_FIRST_FIVE = [
    {
        "id": "deal-001",
        "client": "Greenleaf Hospital",
        "industry": "healthcare",
        "proposal_text": "We will build a patient booking app with online payments. We will deliver soon after the design is approved. The total cost is Rs 8,50,000.",
        "result": "lost",
        "weakness": "vague_timeline",
        "reason": "The client said there were no clear delivery dates.",
        "reason_source": "client_said"
    },
    {
        "id": "deal-002",
        "client": "City Care Clinic",
        "industry": "healthcare",
        "proposal_text": "Our team will create a clinic management system for doctors and staff. Week 1-2: design. Week 3-8: development. Week 9: testing. Total cost: Rs 6,20,000.",
        "result": "lost",
        "weakness": "no_security",
        "reason": "The client said the proposal did not explain how patient data would be protected.",
        "reason_source": "client_said"
    },
    {
        "id": "deal-003",
        "client": "Northstar Logistics",
        "industry": "logistics",
        "proposal_text": "We will build a delivery tracking portal. Week 1-2: design. Week 3-6: development. Week 7: testing and launch. Cost: Rs 4,80,000, split into three payments. Support is free for 3 months.",
        "result": "won",
        "weakness": "none",
        "reason": "The client liked the weekly plan and clear payments.",
        "reason_source": "client_said"
    },
    {
        "id": "deal-004",
        "client": "Bluewave Retail",
        "industry": "retail",
        "proposal_text": "We will redesign your online store and improve its speed. We will finish the work quickly. Cost: Rs 3,40,000.",
        "result": "lost",
        "weakness": "vague_timeline",
        "reason": "The client chose a company that gave exact dates.",
        "reason_source": "client_said"
    },
    {
        "id": "deal-005",
        "client": "Sunrise Diagnostics",
        "industry": "healthcare",
        "proposal_text": "We will create a lab report portal in 8 weeks. The price will depend on the final work. Reports can be downloaded as PDF files.",
        "result": "lost",
        "weakness": "unclear_pricing",
        "reason": "The final price was probably not clear enough.",
        "reason_source": "ai_guess"
    }
]


def get_healthcare_support_failures(deals):

    return [
        deal for deal in deals
        if deal["industry"] == "healthcare"
        and deal["result"] == "lost"
        and deal["weakness"] == "no_support_plan"
        and deal["reason_source"] == "client_said"
    ]


def expected_support_trust_score(deals):

    score = 0.0

    for deal in deals:

        if deal["weakness"] != "no_support_plan":
            continue

        if deal["result"] == "won":
            score -= 1.0

        elif deal["reason_source"] == "client_said":
            score += 1.0

        elif deal["reason_source"] == "ai_guess":
            score += 0.5

    return score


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
            deal["id"] for deal in DEALS
        }

        self.assertEqual(actual_ids, expected_ids)

    def test_deal_order(self):

        expected_ids = [
            f"deal-{number:03d}"
            for number in range(1, 21)
        ]

        actual_ids = [
            deal["id"] for deal in DEALS
        ]

        self.assertEqual(actual_ids, expected_ids)

    def test_required_fields(self):

        for deal in DEALS:

            with self.subTest(deal=deal["id"]):

                self.assertEqual(
                    set(deal.keys()),
                    REQUIRED_FIELDS
                )

                for field in REQUIRED_FIELDS:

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
            deal["result"] for deal in DEALS
        )

        self.assertEqual(results["lost"], 15)
        self.assertEqual(results["won"], 5)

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

        result = prepare_past_deals(DEALS, 0)

        self.assertEqual(result, [])

    def test_memory_five(self):

        result = prepare_past_deals(DEALS[:5], 5)

        self.assertEqual(result, DEALS[:5])

    def test_memory_twenty(self):

        result = prepare_past_deals(DEALS, 20)

        self.assertEqual(result, DEALS)

    def test_memory_five_expected_ids(self):

        expected_ids = [
            f"deal-{number:03d}"
            for number in range(1, 6)
        ]

        actual_ids = [
            deal["id"]
            for deal in DEALS[:5]
        ]

        self.assertEqual(actual_ids, expected_ids)

    def test_both_feedback_sources_exist(self):

        sources = {
            deal["reason_source"]
            for deal in DEALS
        }

        self.assertEqual(sources, VALID_SOURCES)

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

    def test_first_five_preserved_exactly(self):

        self.assertEqual(
            DEALS[:5],
            EXPECTED_FIRST_FIVE
        )

    def test_healthcare_support_failure_count(self):

        failures = get_healthcare_support_failures(
            DEALS[5:]
        )

        self.assertGreaterEqual(len(failures), 5)

    def test_support_failures_spread_across_dataset(self):

        failures = get_healthcare_support_failures(
            DEALS[5:]
        )

        numbers = [
            int(deal["id"].split("-")[1])
            for deal in failures
        ]

        self.assertTrue(
            any(6 <= n <= 10 for n in numbers)
        )

        self.assertTrue(
            any(11 <= n <= 15 for n in numbers)
        )

        self.assertTrue(
            any(16 <= n <= 20 for n in numbers)
        )

    def test_support_failure_reasons_are_distinct(self):

        failures = get_healthcare_support_failures(
            DEALS[5:]
        )

        reasons = [
            deal["reason"].strip().casefold()
            for deal in failures
        ]

        self.assertEqual(
            len(reasons),
            len(set(reasons))
        )

    def test_support_failure_reasons_are_relevant(self):

        failures = get_healthcare_support_failures(
            DEALS[5:]
        )

        keywords = [
            "night",
            "weekend",
            "holiday",
            "outside normal business hours",
            "round-the-clock",
            "24/7"
        ]

        for deal in failures:

            with self.subTest(deal=deal["id"]):

                reason = deal["reason"].lower()

                self.assertTrue(
                    any(word in reason for word in keywords)
                )

    def test_support_failure_proposals_have_dates(self):

        failures = get_healthcare_support_failures(
            DEALS[5:]
        )

        date_pattern = (
            r"\b(?:January|February|March|April|May|June|"
            r"July|August|September|October|November|December)"
            r"\s+\d{1,2}\b"
        )

        for deal in failures:

            with self.subTest(deal=deal["id"]):

                dates = re.findall(
                    date_pattern,
                    deal["proposal_text"],
                    re.IGNORECASE
                )

                self.assertGreaterEqual(len(dates), 2)

    def test_support_failure_proposals_have_security(self):

        failures = get_healthcare_support_failures(
            DEALS[5:]
        )

        for deal in failures:

            with self.subTest(deal=deal["id"]):

                proposal = deal["proposal_text"].lower()

                self.assertTrue(
                    "encryption" in proposal
                    or "encrypted" in proposal
                )

                self.assertTrue(
                    any(
                        keyword in proposal
                        for keyword in [
                            "role-based",
                            "access controls",
                            "restricted staff permissions",
                            "multi-factor authentication"
                        ]
                    )
                )

    def test_support_failure_proposals_have_pricing(self):

        failures = get_healthcare_support_failures(
            DEALS[5:]
        )

        for deal in failures:

            with self.subTest(deal=deal["id"]):

                proposal = deal["proposal_text"].lower()

                self.assertRegex(
                    proposal,
                    r"\brs\s+\d[\d,]*"
                )

                self.assertIn("fixed", proposal)

    def test_support_failure_proposals_omit_support(self):

        failures = get_healthcare_support_failures(
            DEALS[5:]
        )

        support_keywords = [
            "maintenance",
            "technical support",
            "technical assistance",
            "24/7",
            "post-launch support",
            "helpdesk"
        ]

        for deal in failures:

            with self.subTest(deal=deal["id"]):

                proposal = deal["proposal_text"].lower()

                for keyword in support_keywords:

                    self.assertNotIn(
                        keyword,
                        proposal
                    )

    def test_memory_five_has_no_support_failures(self):

        failures = get_healthcare_support_failures(
            DEALS[:5]
        )

        self.assertEqual(len(failures), 0)

    def test_memory_twenty_has_support_failures(self):

        failures = get_healthcare_support_failures(
            DEALS
        )

        self.assertGreaterEqual(len(failures), 5)

    def test_expected_support_trust_growth(self):

        memory_five_score = expected_support_trust_score(
            DEALS[:5]
        )

        memory_twenty_score = expected_support_trust_score(
            DEALS
        )

        self.assertEqual(memory_five_score, 0.0)

        self.assertGreaterEqual(
            memory_twenty_score,
            5.0
        )

        self.assertGreater(
            memory_twenty_score,
            memory_five_score
        )

    def test_unique_client_names(self):

        clients = [
            deal["client"].strip().casefold()
            for deal in DEALS
        ]

        self.assertEqual(
            len(clients),
            len(set(clients))
        )

    def test_feedback_source_distribution(self):

        sources = Counter(
            deal["reason_source"]
            for deal in DEALS
        )

        self.assertEqual(sources["client_said"], 17)
        self.assertEqual(sources["ai_guess"], 3)


def print_dataset_summary():

    print("\n" + "=" * 60)
    print("DEALSCAR DATASET SUMMARY")
    print("=" * 60)

    print(f"Total deals: {len(DEALS)}")

    print("\nDeal outcomes:")

    results = Counter(
        deal["result"] for deal in DEALS
    )

    for result, count in results.items():
        print(f"  {result}: {count}")

    print("\nWeakness distribution:")

    weaknesses = Counter(
        deal["weakness"] for deal in DEALS
    )

    for weakness, count in weaknesses.items():
        print(f"  {weakness}: {count}")

    print("\nFeedback sources:")

    sources = Counter(
        deal["reason_source"] for deal in DEALS
    )

    for source, count in sources.items():
        print(f"  {source}: {count}")

    print("\nHealthcare support-plan failures:")

    failures = get_healthcare_support_failures(DEALS)

    for deal in failures:
        print(f"  {deal['id']}: {deal['client']}")

    print(f"  Total: {len(failures)}")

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

    print("\nExpected support-plan trust scores:")

    print("  Memory 0: Not applicable")

    print(
        "  Memory 5:",
        expected_support_trust_score(DEALS[:5])
    )

    print(
        "  Memory 20:",
        expected_support_trust_score(DEALS)
    )

    print("=" * 60)


if __name__ == "__main__":

    print_dataset_summary()

    unittest.main(verbosity=2)
