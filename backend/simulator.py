
from .ai import analyze_draft


WEAKNESS_PENALTIES = {
    "no_security": 25,
    "vague_timeline": 20,
    "unclear_pricing": 20,
    "no_support_plan": 15,
    "no_similar_work": 10
}


def calculate_win_score(analysis):
    """
    Calculate proposal readiness from detected weaknesses.
    This is not a probability of winning a deal.
    """

    if not isinstance(analysis, dict):
        raise ValueError("Analysis must be a dictionary.")

    warnings = analysis.get("warnings")

    if not isinstance(warnings, list):
        raise ValueError("Warnings must be a list.")

    score = 100
    deductions = []
    seen_weaknesses = set()

    for warning in warnings:

        weakness = warning.get("weakness")

        if weakness not in WEAKNESS_PENALTIES:
            raise ValueError("Unknown weakness.")

        if weakness in seen_weaknesses:
            continue

        seen_weaknesses.add(weakness)

        penalty = WEAKNESS_PENALTIES[weakness]
        score -= penalty

        deductions.append({
            "weakness": weakness,
            "points_deducted": penalty
        })

    score = max(0, min(100, score))

    if score >= 80:
        readiness = "strong"

    elif score >= 50:
        readiness = "moderate"

    else:
        readiness = "weak"

    return {
        "win_score": score,
        "readiness": readiness,
        "risk": analysis.get("risk"),
        "total_weaknesses": len(seen_weaknesses),
        "deductions": deductions,
        "score_type": "heuristic_proposal_readiness",
        "disclaimer": (
            "This score measures detected proposal "
            "weaknesses, not the probability of winning."
        )
    }


def simulate_proposal(
    client,
    original_draft,
    improved_draft,
    past_deals,
    memory_level=20
):
    """
    Compare original and improved proposals.
    """

    if memory_level not in (0, 5, 20):
        raise ValueError("Memory level must be 0, 5 or 20.")

    if not isinstance(original_draft, str):
        raise ValueError("Original proposal must be text.")

    if not isinstance(improved_draft, str):
        raise ValueError("Improved proposal must be text.")

    if not original_draft.strip():
        raise ValueError("Original proposal cannot be empty.")

    if not improved_draft.strip():
        raise ValueError("Improved proposal cannot be empty.")

    if original_draft.strip() == improved_draft.strip():
        raise ValueError("Both proposals are identical.")

    # Use general analysis for comparable readiness scores.
    # Memory-backed warnings are evaluated separately.

    original_analysis = analyze_draft(
        client,
        original_draft,
        [],
        0
    )

    improved_analysis = analyze_draft(
        client,
        improved_draft,
        [],
        0
    )

    original_score = calculate_win_score(
        original_analysis
    )

    improved_score = calculate_win_score(
        improved_analysis
    )

    original_weaknesses = {
        warning["weakness"]
        for warning in original_analysis["warnings"]
    }

    improved_weaknesses = {
        warning["weakness"]
        for warning in improved_analysis["warnings"]
    }

    resolved_weaknesses = sorted(
        original_weaknesses - improved_weaknesses
    )

    remaining_weaknesses = sorted(
        original_weaknesses & improved_weaknesses
    )

    new_weaknesses = sorted(
        improved_weaknesses - original_weaknesses
    )

    score_change = (
        improved_score["win_score"]
        - original_score["win_score"]
    )

    if score_change > 0:
        status = "improved"

    elif score_change < 0:
        status = "worsened"

    else:
        status = "unchanged"

    if memory_level == 0:

        historical_analysis = {
            "original": original_analysis,
            "improved": improved_analysis
        }

    else:

        memories = list(past_deals or [])

        historical_analysis = {
            "original": analyze_draft(
                client,
                original_draft,
                memories,
                memory_level
            ),
            "improved": analyze_draft(
                client,
                improved_draft,
                memories,
                memory_level
            )
        }

    return {
        "client": client,
        "memory_level": memory_level,
        "original": {
            "analysis": original_analysis,
            "score": original_score
        },
        "improved": {
            "analysis": improved_analysis,
            "score": improved_score
        },
        "comparison": {
            "score_change": score_change,
            "status": status,
            "resolved_weaknesses": resolved_weaknesses,
            "remaining_weaknesses": remaining_weaknesses,
            "new_weaknesses": new_weaknesses
        },
        "historical_analysis": historical_analysis,
        "disclaimer": (
            "Simulation estimates proposal readiness. "
            "It does not predict actual deal outcomes."
        )
    }
