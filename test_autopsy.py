
import json
from pathlib import Path
from backend.autopsy import analyze_deal


BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "deals.json"

with open(DATA_PATH, "r", encoding="utf-8") as file:
    deals = json.load(file)


TEST_DEAL_IDS = [
    "deal-001",
    "deal-002",
    "deal-005",
    "deal-014"
]

passed = 0
failed = 0

for deal_id in TEST_DEAL_IDS:

    print("\n" + "=" * 60)
    print(f"TESTING AUTOPSY: {deal_id}")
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

        result = analyze_deal(deal)

        print(json.dumps(
            result,
            indent=4,
            ensure_ascii=False
        ))

        assert result["deal_id"] == deal["id"]
        assert result["client"] == deal["client"]
        assert result["result"] == deal["result"]

        assert result["reason"].strip()
        assert result["lesson"].strip()
        assert result["recommendation"].strip()

        assert (
            result["evidence"] == "Missing"
            or result["evidence"] in deal["proposal_text"]
        )

        assert result["source"] == "ai_guess"

        if deal["result"] == "won":
            assert result["positive_takeaway"]

        print("\nValidation: PASSED")
        passed += 1

    except Exception as error:

        print(f"\nValidation: FAILED - {error}")
        failed += 1


print("\n" + "=" * 60)
print("FINAL AUTOPSY TEST RESULTS")
print("=" * 60)
print(f"Total tests: {len(TEST_DEAL_IDS)}")
print(f"Passed: {passed}")
print(f"Failed: {failed}")
