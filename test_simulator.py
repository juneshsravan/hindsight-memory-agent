
import argparse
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
skipped = 0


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

        print(
            f"Validation: FAILED - "
            f"{type(error).__name__}: {error}"
        )

        failed += 1


def create_analysis(weaknesses):

    return {
        "risk": "medium" if weaknesses else "low",
        "warnings": [
            {"weakness": weakness}
            for weakness in weaknesses
        ]
    }


def verify_score(
    weaknesses,
    expected_score,
    expected_readiness
):

    analysis = create_analysis(weaknesses)

    result = calculate_win_score(analysis)

    print(json.dumps(result, indent=4))

    assert result["win_score"] == expected_score

    assert result["readiness"] == expected_readiness

    assert 0 <= result["win_score"] <= 100

    assert result["total_weaknesses"] == len(
        set(weaknesses)
    )


def test_no_weaknesses():

    verify_score([], 100, "strong")


def test_all_weaknesses():

    verify_score(
        [
            "no_security",
            "vague_timeline",
            "unclear_pricing",
            "no_support_plan",
            "no_similar_work"
        ],
        10,
        "weak"
    )


def test_duplicate_weaknesses():

    verify_score(
        [
            "vague_timeline",
            "vague_timeline"
        ],
        80,
        "strong"
    )


def test_security_deduction():

    verify_score(
        ["no_security"],
        75,
        "moderate"
    )


def test_timeline_deduction():

    verify_score(
        ["vague_timeline"],
        80,
        "strong"
    )


def test_pricing_deduction():

    verify_score(
        ["unclear_pricing"],
        80,
        "strong"
    )


def test_support_deduction():

    verify_score(
        ["no_support_plan"],
        85,
        "strong"
    )


def test_similar_work_deduction():

    verify_score(
        ["no_similar_work"],
        90,
        "strong"
    )


def test_combined_weaknesses():

    verify_score(
        [
            "no_security",
            "vague_timeline"
        ],
        55,
        "moderate"
    )


def test_moderate_boundary():

    verify_score(
        [
            "no_security",
            "no_support_plan",
            "no_similar_work"
        ],
        50,
        "moderate"
    )


def test_weak_readiness():

    verify_score(
        [
            "no_security",
            "vague_timeline",
            "unclear_pricing"
        ],
        35,
        "weak"
    )


def test_offline_improvement():

    original = calculate_win_score(
        create_analysis([
            "no_security",
            "vague_timeline",
            "unclear_pricing",
            "no_support_plan",
            "no_similar_work"
        ])
    )

    improved = calculate_win_score(
        create_analysis([
            "no_similar_work"
        ])
    )

    original_score = original["win_score"]
    improved_score = improved["win_score"]

    improvement = improved_score - original_score

    print("Original score:", original_score)
    print("Improved score:", improved_score)
    print("Score improvement:", improvement)

    assert original_score == 10
    assert improved_score == 90
    assert improvement == 80

    assert improved["readiness"] == "strong"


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
        client="Demo Healthcare",
        original_draft=original_draft,
        improved_draft=improved_draft,
        past_deals=deals,
        memory_level=20
    )

    print(json.dumps(
        result,
        indent=4,
        ensure_ascii=True
    ))

    original_score = (
        result["original"]["score"]["win_score"]
    )

    improved_score = (
        result["improved"]["score"]["win_score"]
    )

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


def main():

    global skipped

    parser = argparse.ArgumentParser(
        description="DealScar Simulator tests"
    )

    parser.add_argument(
        "--live",
        action="store_true",
        help="Include live Groq API testing"
    )

    args = parser.parse_args()

    print("=" * 60)
    print("DEALSCAR SIMULATOR TEST SUITE")
    print("=" * 60)

    print(
        "Testing mode:",
        "LIVE + OFFLINE" if args.live else "OFFLINE"
    )

    tests = [
        ("NO WEAKNESSES", test_no_weaknesses),
        ("ALL FIVE WEAKNESSES", test_all_weaknesses),
        ("DUPLICATE WEAKNESSES", test_duplicate_weaknesses),
        ("SECURITY DEDUCTION", test_security_deduction),
        ("TIMELINE DEDUCTION", test_timeline_deduction),
        ("PRICING DEDUCTION", test_pricing_deduction),
        ("SUPPORT DEDUCTION", test_support_deduction),
        ("SIMILAR WORK DEDUCTION", test_similar_work_deduction),
        ("COMBINED WEAKNESSES", test_combined_weaknesses),
        ("MODERATE BOUNDARY", test_moderate_boundary),
        ("WEAK READINESS", test_weak_readiness),
        ("OFFLINE IMPROVEMENT", test_offline_improvement)
    ]

    for index, (name, function) in enumerate(
        tests,
        start=1
    ):

        run_test(
            f"TEST {index}: {name}",
            function
        )

    if args.live:

        run_test(
            "TEST 13: LIVE PROPOSAL SIMULATION",
            test_simulation
        )

    else:

        print("\n" + "=" * 60)
        print("TEST 13: LIVE PROPOSAL SIMULATION")
        print("=" * 60)

        print("SKIPPED: Live API testing not enabled.")

        skipped += 1

    print("\n" + "=" * 60)
    print("FINAL SIMULATOR TEST RESULTS")
    print("=" * 60)

    print(f"Total tests: {passed + failed + skipped}")
    print(f"Executed: {passed + failed}")
    print(f"Passed: {passed}")
    print(f"Failed: {failed}")
    print(f"Skipped: {skipped}")

    if failed > 0:

        print("\nSIMULATOR TEST SUITE: FAILED")
        raise SystemExit(1)

    elif skipped > 0:

        print("\nOFFLINE SIMULATOR TEST SUITE: PASSED")
        print("Live simulation verification pending.")

    else:

        print("\nFULL SIMULATOR TEST SUITE: PASSED")


if __name__ == "__main__":
    main()
