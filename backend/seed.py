
"""Seed DealScar historical deals into Hindsight."""

from . import memory


def seed_memory():

    client = memory.get_client()

    try:

        for level, bank in memory.BANKS.items():

            client.create_bank(
                bank_id=bank
            )

            deals = memory.deals_for_level(level)

            print(
                f"\nSeeding {bank}: "
                f"{len(deals)} deals"
            )

            for deal in deals:

                memory.retain_deal(
                    client,
                    bank,
                    deal
                )

                print(
                    f"{bank}: saved "
                    f"{deal['id']} "
                    f"({deal['client']})"
                )

        print("\nDone. Memory is ready.")

    finally:

        client.close()


if __name__ == "__main__":

    seed_memory()
