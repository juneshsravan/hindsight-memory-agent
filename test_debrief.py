
import json
from pathlib import Path
from backend.debrief import generate_debrief, classify_feedback


BASE_DIR = Path(__file__).resolve().parent
DATA_PATH = BASE_DIR / "data" / "deals.json"

with open(DATA_PATH, "r", encoding="utf-8") as file:
    deals = json.load(file)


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
    print(f"TESTING DEBRIEF: {deal_id}")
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

        assert deal["result"] == expected_result

        result = generate_debrief(deal)

        print(json.dumps(
            result,
            indent=4,
            ensure_ascii=True
        ))

        # Validate deal identity

        assert result["deal_id"] == deal["id"]
        assert result["client"] == deal["client"]
        assert result["result"] == deal["result"]

        # Validate questions

        questions = result["questions"]

        assert isinstance(questions, list)
        assert len(questions) == 5

        unique_questions = set()

        for index, question in enumerate(
            questions,
            start=1
        ):

            assert question["id"] == index

            assert isinstance(
                question["question"],
                str
            )

            assert isinstance(
                question["purpose"],
                str
            )

            assert question["question"].strip()
            assert question["purpose"].strip()

            # Unanswered questions must not
            # contain invented client feedback.

            assert question["answer"] is None
            assert question["source"] is None

            normalized = " ".join(
                question["question"].casefold().split()
            ).rstrip("?!. ")

            assert normalized

            unique_questions.add(normalized)

        assert len(unique_questions) == 5, (
            "Duplicate debrief questions detected"
        )

        print("\nValidation: PASSED")
        passed += 1

    except Exception as error:

        print(
            f"\nValidation: FAILED - "
            f"{type(error).__name__}: {error}"
        )

        failed += 1


print("\n" + "=" * 60)
print("TESTING FEEDBACK CLASSIFICATION")
print("=" * 60)


# Test 7: Client-confirmed feedback

try:

    answer = "The client said the timeline was unclear."

    confirmed_feedback = classify_feedback(
        answer,
        client_confirmed=True
    )

    assert confirmed_feedback["source"] == "client_said"
    assert confirmed_feedback["answer"] == answer

    print("Client said classification: PASSED")
    passed += 1

except Exception as error:

    print(f"Validation: FAILED - {error}")
    failed += 1


# Test 8: AI-inferred feedback

try:

    answer = "The client may have preferred a lower price."

    inferred_feedback = classify_feedback(
        answer,
        client_confirmed=False
    )

    assert inferred_feedback["source"] == "ai_guess"
    assert inferred_feedback["answer"] == answer

    print("AI guess classification: PASSED")
    passed += 1

except Exception as error:

    print(f"Validation: FAILED - {error}")
    failed += 1


# Test 9: Empty feedback rejection

try:

    try:

        classify_feedback(
            "   ",
            client_confirmed=True
        )

    except ValueError:

        print("Empty feedback rejection: PASSED")
        passed += 1

    else:

        raise AssertionError(
            "Empty feedback was accepted"
        )

except Exception as error:

    print(f"Validation: FAILED - {error}")
    failed += 1


# Test 10: Invalid confirmation type

try:

    try:

        classify_feedback(
            "The support plan was unclear.",
            client_confirmed="yes"
        )

    except (ValueError, TypeError):

        print("Invalid confirmation rejection: PASSED")
        passed += 1

    else:

        raise AssertionError(
            "Invalid confirmation type was accepted"
        )

except Exception as error:

    print(f"Validation: FAILED - {error}")
    failed += 1


# Test 11: Feedback whitespace normalization

try:

    feedback = classify_feedback(
        "   The client needed weekend support.   ",
        client_confirmed=True
    )

    assert feedback["answer"] == (
        "The client needed weekend support."
    )

    assert feedback["source"] == "client_said"

    print("Feedback normalization: PASSED")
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

    print("\nDEBRIEF TEST SUITE: FAILED")
    raise SystemExit(1)

else:

    print("\nDEBRIEF TEST SUITE: PASSED")
