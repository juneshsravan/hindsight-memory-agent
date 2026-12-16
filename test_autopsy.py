
import json
from pathlib import Path
from backend.autopsy import analyze_deal


BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "deals.json"

with open(DATA_PATH, "r", encoding="utf-8") as file:
    deals = json.load(file)


VALID_WEAKNESSES = {
    "no_security",
    "vague_timeline",
    "unclear_pricing",
    "no_support_plan",
    "no_similar_work",
    "none"
}


TEST_CASES = [
    ("deal-001", "Vague timeline", "lost"),
    ("deal-002", "Missing security", "lost"),
    ("deal-003", "Successful logistics proposal", "won"),
    ("deal-006", "Missing healthcare support plan", "lost"),
    ("deal-011", "AI-inferred feedback", "lost"),
    ("deal-020", "Successful healthcare proposal", "won")
]


passed = 0
failed = 0


for deal_id, scenario, expected_result in TEST_CASES:

    print("\n" + "=" * 60)
    print(f"TESTING AUTOPSY: {deal_id}")
    print(f"SCENARIO: {scenario}")
    print("=" * 60)

    deal = next(
        (d for d in deals if d["id"] == deal_id),
        None
    )

    if deal is None:

        print("Deal not found.")
        failed += 1
        continue

    try:

        assert deal["result"] == expected_result, (
            "Unexpected dataset outcome"
        )

        result = analyze_deal(deal)

        print(json.dumps(
            result,
            indent=4,
            ensure_ascii=False
        ))

        # Validate deal identity

        assert result["deal_id"] == deal["id"]
        assert result["client"] == deal["client"]
        assert result["result"] == deal["result"]

        # Validate weakness

        assert result["weakness"] in VALID_WEAKNESSES

        # Validate analysis fields

        for field in [
            "reason",
            "lesson",
            "recommendation"
        ]:

            assert isinstance(result[field], str)
            assert result[field].strip()

        # Validate historical evidence

        assert isinstance(result["evidence"], str)
        assert result["evidence"].strip()

        assert (
            result["evidence"] == "Missing"
            or result["evidence"] in deal["proposal_text"]
        ), "Historical evidence was fabricated"

        # AI-generated analysis must not be
        # presented as direct client feedback

        assert result["source"] == "ai_guess"

        # Validate successful deals

        if deal["result"] == "won":

            assert isinstance(
                result["positive_takeaway"],
                str
            )

            assert result["positive_takeaway"].strip()

        # Validate healthcare support failure

        if deal_id == "deal-006":

            assert result["weakness"] == "no_support_plan", (
                "Healthcare support weakness was not identified"
            )

        # Validate AI-inferred feedback scenario

        if deal_id == "deal-011":

            assert deal["reason_source"] == "ai_guess"
            assert result["source"] == "ai_guess"

        print("\nValidation: PASSED")

        passed += 1

    except Exception as error:

        print(
            f"\nValidation: FAILED - "
            f"{type(error).__name__}: {error}"
        )

        failed += 1


print("\n" + "=" * 60)
print("FINAL AUTOPSY TEST RESULTS")
print("=" * 60)

print(f"Total tests: {len(TEST_CASES)}")
print(f"Passed: {passed}")
print(f"Failed: {failed}")

if failed > 0:

    print("\nAUTOPSY TEST SUITE: FAILED")
    raise SystemExit(1)

else:

    print("\nAUTOPSY TEST SUITE: PASSED")
