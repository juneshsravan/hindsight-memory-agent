"""Loads data/deals.json into Hindsight. Run it again whenever deals.json changes."""
import memory

client = memory.get_client()
try:
    for level, bank in memory.BANKS.items():
        client.create_bank(bank_id=bank)
        for deal in memory.deals_for_level(level):
            memory.retain_deal(client, bank, deal)
            print(f"{bank}: saved {deal['id']} ({deal['client']})")
    print("Done. Memory is ready.")
finally:
    client.close()
