
import json
from pathlib import Path
from backend.simulator import (
    calculate_win_score,
    simulate_proposal
)


BASE_DIR = Path(__file__).resolve().parent

with open(
    BASE_DIR / "data" / "deals.json",
    "r",
    encoding="utf-8"
) as file:
    deals = json.load(file)


passed = 0
failed = 0


def run_test(name, test_function):
    global passed, failed

    print("\n" + "=" * 60)
    print(name)
    print("=" * 60)

    try:
        test_function()
        print("Validation: PASSED")
        passed += 1

    except Exception as error:
        print(f"Validation: FAILED - {error}")
        failed += 1


def test_no_weaknesses():

    analysis = {
        "risk": "low",
        "warnings": []
    }

    result = calculate_win_score(analysis)

    print(json.dumps(result, indent=4))

    assert result["win_score"] == 100
    assert result["readiness"] == "strong"


def test_all_weaknesses():

    analysis = {
        "risk": "high",
        "warnings": [
            {"weakness": "no_security"},
            {"weakness": "vague_timeline"},
            {"weakness": "unclear_pricing"},
            {"weakness": "no_support_plan"},
            {"weakness": "no_similar_work"}
        ]
    }

    result = calculate_win_score(analysis)

    print(json.dumps(result, indent=4))

    assert result["win_score"] == 10
    assert result["readiness"] == "weak"


def test_duplicate_weaknesses():

    analysis = {
        "risk": "medium",
        "warnings": [
            {"weakness": "vague_timeline"},
            {"weakness": "vague_timeline"}
        ]
    }

    result = calculate_win_score(analysis)

    print(json.dumps(result, indent=4))

    assert result["win_score"] == 80
    assert result["total_weaknesses"] == 1


def test_simulation():

    original_draft = (
        "We will develop your hospital management "
        "website soon. The platform will include "
        "patient registration, medical records and "
        "appointment booking. Pricing will be "
        "discussed later. Our team will provide "
        "a modern and user-friendly platform."
    )

    improved_draft = (
        "We will develop your hospital management "
        "website within 8 weeks. "
        "Weeks 1-2: requirements and design. "
        "Weeks 3-6: development. "
        "Week 7: testing. Week 8: deployment. "
        "The total project cost is INR 80,000, "
        "with 30% advance, 40% after development "
        "and 30% after deployment. "
        "Patient records will be protected using "
        "encryption, role-based access controls "
        "and secure backups. "
        "We will provide 90 days of post-launch "
        "maintenance and bug-fix support, with "
        "responses within one business day."
    )

    result = simulate_proposal(
        client="Apollo Demo Healthcare",
        original_draft=original_draft,
        improved_draft=improved_draft,
        past_deals=deals,
        memory_level=20
    )

    print(json.dumps(
        result,
        indent=4,
        ensure_ascii=False
    ))

    original_score = result["original"]["score"]["win_score"]
    improved_score = result["improved"]["score"]["win_score"]

    print("\nOriginal score:", original_score)
    print("Improved score:", improved_score)
    print(
        "Score improvement:",
        result["comparison"]["score_change"]
    )

    assert 0 <= original_score <= 100
    assert 0 <= improved_score <= 100

    assert improved_score > original_score

    assert result["comparison"]["score_change"] == (
        improved_score - original_score
    )

    assert result["comparison"]["status"] == "improved"

    assert len(
        result["comparison"]["resolved_weaknesses"]
    ) > 0


run_test(
    "TEST 1: NO WEAKNESSES",
    test_no_weaknesses
)

run_test(
    "TEST 2: ALL FIVE WEAKNESSES",
    test_all_weaknesses
)

run_test(
    "TEST 3: DUPLICATE WEAKNESSES",
    test_duplicate_weaknesses
)

run_test(
    "TEST 4: PROPOSAL SIMULATION",
    test_simulation
)


print("\n" + "=" * 60)
print("FINAL SIMULATOR TEST RESULTS")
print("=" * 60)

print(f"Total tests: {passed + failed}")
print(f"Passed: {passed}")
print(f"Failed: {failed}")

if failed > 0:
    raise SystemExit(1)
