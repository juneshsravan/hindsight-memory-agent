"""Everything about memory: the deals file, Hindsight and lesson trust levels."""
import json
import os
import threading
from pathlib import Path

from dotenv import load_dotenv
from hindsight_client import Hindsight

ROOT = Path(__file__).resolve().parent.parent
DEALS_FILE = ROOT / "data" / "deals.json"
load_dotenv(ROOT / ".env")

BANKS = {5: "dealscar-5", 20: "dealscar-20"}
file_lock = threading.Lock()


# ---------- Deals file ----------

def load_deals():
    return json.loads(DEALS_FILE.read_text(encoding="utf-8"))


def deals_for_level(level):
    """Level 0 knows nothing, level 5 knows the first 5 deals, level 20 knows all."""
    if level == 0:
        return []
    deals = load_deals()
    return deals[:5] if level == 5 else deals


# ---------- Hindsight ----------

def get_client():
    key = os.getenv("HINDSIGHT_API_KEY")
    if not key:
        raise RuntimeError("HINDSIGHT_API_KEY is missing from the .env file")
    url = os.getenv("HINDSIGHT_BASE_URL", "https://api.hindsight.vectorize.io")
    return Hindsight(base_url=url, api_key=key, timeout=90.0)


def retain_deal(client, bank, deal):
    """Save one deal. The same document_id replaces the old copy, so no duplicates."""
    source = "the client said this" if deal["reason_source"] == "client_said" else "this is an AI guess"
    content = (
        f"We {deal['result'].upper()} the {deal['client']} proposal ({deal['industry']}). "
        f"Weakness: {deal['weakness']}. Reason: {deal['reason']} ({source}). "
        f"Proposal text: {deal['proposal_text']}"
    )
    client.retain(bank_id=bank, content=content, context="past proposal result", document_id=deal["id"])


def add_deal(new_deal):
    """Save to Hindsight first, then to the file. If Hindsight fails, nothing is written."""
    with file_lock:
        deals = load_deals()
        number = max((int(d["id"].split("-")[1]) for d in deals), default=0) + 1
        deal = {"id": f"deal-{number:03d}", **new_deal}
        client = get_client()
        try:
            retain_deal(client, BANKS[20], deal)
        finally:
            client.close()
        deals.append(deal)
        temp = DEALS_FILE.with_suffix(".tmp")
        temp.write_text(json.dumps(deals, indent=2, ensure_ascii=False), encoding="utf-8")
        temp.replace(DEALS_FILE)
    return deal["id"]


def recall_deals(draft_text, client_name, level):
    """Ask Hindsight which past deals matter for this draft."""
    if level == 0:
        return []
    query = f"Past proposals like this one, and why they were won or lost. Client: {client_name}. Draft: {draft_text[:1000]}"
    client = get_client()
    try:
        # Only these two types link back to the original deal through document_id.
        result = client.recall(bank_id=BANKS[level], query=query, types=["world", "experience"])
    finally:
        client.close()
    known = {d["id"]: d for d in deals_for_level(level)}
    found = []
    for memory in result.results:
        deal = known.get(memory.document_id)
        if deal and deal not in found:
            found.append(deal)
    return found[:8]


# ---------- Trust level ----------

def trust_level(weakness, level):
    """Lost deals make a lesson stronger. A win with the same weakness makes it weaker."""
    score = 0
    for deal in deals_for_level(level):
        if deal["weakness"] != weakness:
            continue
        if deal["result"] == "won":
            score -= 1
        else:
            score += 1 if deal["reason_source"] == "client_said" else 0.5
    if score >= 4:
        return "strong"
    return "medium" if score >= 2 else "weak"
