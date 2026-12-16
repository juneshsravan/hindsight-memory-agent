
import json
from pathlib import Path
from backend.debrief import generate_debrief, classify_feedback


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
    print(f"TESTING DEBRIEF: {deal_id}")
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

        result = generate_debrief(deal)

        print(json.dumps(
            result,
            indent=4,
            ensure_ascii=False
        ))

        assert result["deal_id"] == deal["id"]
        assert result["client"] == deal["client"]
        assert result["result"] == deal["result"]

        questions = result["questions"]

        assert len(questions) == 5

        unique_questions = set()

        for index, question in enumerate(questions, start=1):

            assert question["id"] == index
            assert question["question"].strip()
            assert question["purpose"].strip()
            assert question["answer"] is None
            assert question["source"] is None

            unique_questions.add(
                question["question"].strip().lower()
            )

        assert len(unique_questions) == 5

        print("\nValidation: PASSED")
        passed += 1

    except Exception as error:

        print(f"\nValidation: FAILED - {error}")
        failed += 1


print("\n" + "=" * 60)
print("TESTING FEEDBACK CLASSIFICATION")
print("=" * 60)


try:

    confirmed_feedback = classify_feedback(
        "The client said the timeline was unclear.",
        client_confirmed=True
    )

    print(json.dumps(
        confirmed_feedback,
        indent=4
    ))

    assert confirmed_feedback["source"] == "client_said"

    print("Client said classification: PASSED")
    passed += 1

except Exception as error:

    print(f"Validation: FAILED - {error}")
    failed += 1


try:

    inferred_feedback = classify_feedback(
        "The client may have preferred a lower price.",
        client_confirmed=False
    )

    print(json.dumps(
        inferred_feedback,
        indent=4
    ))

    assert inferred_feedback["source"] == "ai_guess"

    print("AI guess classification: PASSED")
    passed += 1

except Exception as error:

    print(f"Validation: FAILED - {error}")
    failed += 1


print("\n" + "=" * 60)
print("FINAL DEBRIEF TEST RESULTS")
print("=" * 60)

print(f"Total tests: {passed + failed}")
print(f"Passed: {passed}")
print(f"Failed: {failed}")

if failed > 0:
    raise SystemExit(1)
