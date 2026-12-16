"""DealScar API. Run from the backend folder: python -m uvicorn main:app --reload"""
import logging
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

import ai
import memory

log = logging.getLogger("uvicorn.error")
app = FastAPI(title="DealScar")
app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["*"], allow_headers=["*"])


class NewDeal(BaseModel):
    client: str = Field(min_length=1)
    industry: str = Field(min_length=1)
    proposal_text: str = Field(min_length=10, max_length=20000)
    result: Literal["won", "lost"]
    weakness: Literal["no_security", "vague_timeline", "unclear_pricing", "no_support_plan", "no_similar_work", "none"]
    reason: str = Field(min_length=1)
    reason_source: Literal["client_said", "ai_guess"]


class Draft(BaseModel):
    client: str = Field(min_length=1)
    draft_text: str = Field(min_length=10, max_length=20000)
    memory_level: Literal[0, 5, 20]


@app.get("/deals")
def get_deals():
    return memory.load_deals()


@app.post("/add-deal")
def add_deal(deal: NewDeal):
    try:
        deal_id = memory.add_deal(deal.model_dump())
    except Exception as error:
        log.exception("add-deal failed")
        raise HTTPException(502, f"Could not save the deal: {error}")
    return {"status": "saved", "id": deal_id}


def clean_warnings(raw_warnings, draft_text, past_deals, level):
    """Keep only warnings that can be proved. AI can make things up, so we check it."""
    deals = {d["id"]: d for d in past_deals}
    clean, used = [], set()
    for w in raw_warnings:
        if not isinstance(w, dict):
            continue
        weakness, line, fix = w.get("weakness"), w.get("draft_line"), w.get("fix")
        if weakness not in ai.WEAKNESSES or weakness in used or not line or not fix:
            continue
        if line != "Missing" and line not in draft_text:
            continue
        warning = {"draft_line": line, "past_line": None, "past_deal_id": None, "past_deal": None,
                   "weakness": weakness, "fix": fix, "trust": None}
        if level != 0:
            deal = deals.get(w.get("past_deal_id"))
            past_line = w.get("past_line")
            if not deal or deal["result"] != "lost" or deal["weakness"] != weakness or not past_line:
                continue
            if past_line not in deal["proposal_text"] and past_line not in deal["reason"]:
                continue
            warning.update(past_line=past_line, past_deal_id=deal["id"], past_deal=f"{deal['client']}, lost",
                           trust=memory.trust_level(weakness, level))
        used.add(weakness)
        clean.append(warning)
    return clean


@app.post("/check-draft")
def check_draft(draft: Draft):
    try:
        past_deals = memory.recall_deals(draft.draft_text, draft.client, draft.memory_level)
    except Exception as error:
        log.exception("Hindsight recall failed")
        raise HTTPException(502, f"Could not read memory: {error}")
    if draft.memory_level != 0 and not past_deals:
        raise HTTPException(503, "No past deals found in memory. Run: python seed.py")
    try:
        raw_warnings = ai.find_warnings(draft.draft_text, past_deals)
    except Exception as error:
        log.exception("AI check failed")
        raise HTTPException(502, str(error))

    warnings = clean_warnings(raw_warnings, draft.draft_text, past_deals, draft.memory_level)
    if any(w["trust"] == "strong" for w in warnings):
        risk = "high"
    else:
        risk = "medium" if warnings else "low"
    return {"risk": risk, "warnings": warnings}


# Shows Person 3's screens at http://localhost:8000 once the frontend folder exists.
frontend = memory.ROOT / "frontend"
if frontend.is_dir():
    app.mount("/", StaticFiles(directory=frontend, html=True), name="frontend")
