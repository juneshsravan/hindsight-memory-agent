
import json
from pathlib import Path
from backend.ai import analyze_draft

BASE_DIR = Path(__file__).resolve().parent

# Load the 20 past deals
with open(
    BASE_DIR / "data" / "deals.json",
    "r",
    encoding="utf-8"
) as file:
    deals = json.load(file)

client = "Apollo Demo Healthcare"

draft_text = (
    "We will develop your hospital management website soon. "
    "The platform will include patient registration, "
    "medical records and appointment booking. "
    "Pricing will be discussed later. "
    "Our team will provide a modern and user-friendly platform."
)

# Test all three memory levels
for memory_level in [0, 5, 20]:

    print("\n" + "=" * 60)
    print(f"TESTING MEMORY LEVEL: {memory_level}")
    print("=" * 60)

    past_deals = deals[:memory_level]

    try:
        result = analyze_draft(
            client=client,
            draft_text=draft_text,
            past_deals=past_deals,
            memory_level=memory_level
        )

        print(json.dumps(
            result,
            indent=4,
            ensure_ascii=False
        ))

        print("\nTotal warnings:", len(result["warnings"]))

        for warning in result["warnings"]:

            if memory_level == 0:
                for field in [
                    "past_line",
                    "past_deal_id",
                    "past_deal",
                    "trust"
                ]:
                    assert warning[field] is None

            else:
                matching_deal = next(
                    (
                        deal for deal in past_deals
                        if deal["id"] == warning["past_deal_id"]
                    ),
                    None
                )

                assert matching_deal is not None
                assert matching_deal["result"] == "lost"
                assert matching_deal["weakness"] == warning["weakness"]
                assert warning["past_line"] in matching_deal["proposal_text"]

        assert result["risk"] in ["low", "medium", "high"]

        print("Validation: PASSED")

        if not result["warnings"]:
            print("NOTE: No warnings returned. Review manually.")

    except Exception as error:
        print("Validation: FAILED")
        print("Error:", error)
