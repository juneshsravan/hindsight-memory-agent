
"""DealScar integrated FastAPI backend."""

import logging
from typing import Literal

from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from fastapi.staticfiles import StaticFiles

from pydantic import BaseModel, Field, StrictBool

from . import ai, memory

from .autopsy import analyze_deal

from .debrief import (
    generate_debrief,
    classify_feedback
)

from .simulator import (
    simulate_proposal,
    calculate_win_score
)


log = logging.getLogger("uvicorn.error")


app = FastAPI(
    title="DealScar",
    description="AI proposal checker with historical memory",
    version="1.0.0"
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"]
)


# ==========================================
# REQUEST MODELS
# ==========================================


class NewDeal(BaseModel):

    client: str = Field(min_length=1)

    industry: str = Field(min_length=1)

    proposal_text: str = Field(
        min_length=10,
        max_length=20000
    )

    result: Literal["won", "lost"]

    weakness: Literal[
        "no_security",
        "vague_timeline",
        "unclear_pricing",
        "no_support_plan",
        "no_similar_work",
        "none"
    ]

    reason: str = Field(min_length=1)

    reason_source: Literal[
        "client_said",
        "ai_guess"
    ]


class Draft(BaseModel):

    client: str = Field(min_length=1)

    draft_text: str = Field(
        min_length=10,
        max_length=20000
    )

    memory_level: Literal[0, 5, 20]


class DealRequest(BaseModel):

    deal_id: str = Field(min_length=1)


class FeedbackRequest(BaseModel):

    answer: str = Field(min_length=1)

    client_confirmed: StrictBool = False


class SimulationRequest(BaseModel):

    client: str = Field(min_length=1)

    original_draft: str = Field(
        min_length=10,
        max_length=20000
    )

    improved_draft: str = Field(
        min_length=10,
        max_length=20000
    )

    memory_level: Literal[0, 5, 20] = 20


class ScoreRequest(BaseModel):

    client: str = Field(min_length=1)

    draft_text: str = Field(
        min_length=10,
        max_length=20000
    )


# ==========================================
# HELPER FUNCTIONS
# ==========================================


def get_deal_by_id(deal_id):

    deals = memory.load_deals()

    deal = next(
        (
            item for item in deals
            if item["id"] == deal_id
        ),
        None
    )

    if deal is None:

        raise HTTPException(
            status_code=404,
            detail="Deal not found."
        )

    return deal


def recall_memory(draft_text, client, level):

    if level == 0:

        return []

    try:

        past_deals = memory.recall_deals(
            draft_text,
            client,
            level
        )

    except Exception:

        log.exception("Hindsight recall failed")

        raise HTTPException(
            status_code=502,
            detail="Could not retrieve Hindsight memory."
        )

    if not past_deals:

        raise HTTPException(
            status_code=503,
            detail=(
                "No relevant historical deals were "
                "retrieved. Check Hindsight memory "
                "and dataset seeding."
            )
        )

    return past_deals


def attach_trust(analysis, level):

    warnings = analysis["warnings"]

    for warning in warnings:

        if level == 0:

            warning["trust"] = None

        else:

            warning["trust"] = memory.trust_level(
                warning["weakness"],
                level
            )

    if any(
        warning["trust"] == "strong"
        for warning in warnings
    ):

        analysis["risk"] = "high"

    return analysis


# ==========================================
# HEALTH CHECK
# ==========================================


@app.get("/health")
def health():

    return {
        "status": "running",
        "service": "DealScar",
        "version": "1.0.0"
    }


# ==========================================
# HISTORICAL DEALS
# ==========================================


@app.get("/deals")
def get_deals():

    return memory.load_deals()


@app.post("/add-deal")
def add_deal(deal: NewDeal):
    if os.getenv("PUBLIC_DEMO") == "true":
        raise HTTPException(
            status_code=403,
            detail="Permanent deal additions are disabled in the public demo."
        )
    try:

        deal_id = memory.add_deal(
            deal.model_dump()
        )

    except Exception:

        log.exception("Add deal failed")

        raise HTTPException(
            status_code=502,
            detail="Could not save the deal."
        )

    return {
        "status": "saved",
        "id": deal_id
    }


# ==========================================
# MISTAKE PREVENTION
# ==========================================


@app.post("/check-draft")
def check_draft(draft: Draft):

    past_deals = recall_memory(
        draft.draft_text,
        draft.client,
        draft.memory_level
    )

    try:

        analysis = ai.analyze_draft(
            client=draft.client,
            draft_text=draft.draft_text,
            past_deals=past_deals,
            memory_level=draft.memory_level
        )

        return attach_trust(
            analysis,
            draft.memory_level
        )

    except Exception:

        log.exception("AI proposal check failed")

        raise HTTPException(
            status_code=502,
            detail=(
                "Proposal analysis failed. "
                "Check API availability and retry."
            )
        )


# ==========================================
# DEAL AUTOPSY
# ==========================================


@app.post("/autopsy")
def autopsy(request: DealRequest):

    deal = get_deal_by_id(
        request.deal_id
    )

    try:

        return analyze_deal(deal)

    except Exception:

        log.exception("Deal autopsy failed")

        raise HTTPException(
            status_code=502,
            detail="Could not generate deal autopsy."
        )


# ==========================================
# AI DEBRIEF
# ==========================================


@app.post("/debrief")
def debrief(request: DealRequest):

    deal = get_deal_by_id(
        request.deal_id
    )

    try:

        return generate_debrief(deal)

    except Exception:

        log.exception("Debrief generation failed")

        raise HTTPException(
            status_code=502,
            detail="Could not generate debrief questions."
        )


@app.post("/classify-feedback")
def feedback(request: FeedbackRequest):

    try:

        return classify_feedback(
            answer=request.answer,
            client_confirmed=request.client_confirmed
        )

    except ValueError as error:

        raise HTTPException(
            status_code=422,
            detail=str(error)
        )


# ==========================================
# PROPOSAL SIMULATOR
# ==========================================


@app.post("/simulate")
def simulate(request: SimulationRequest):

    if (
        request.original_draft.strip()
        == request.improved_draft.strip()
    ):

        raise HTTPException(
            status_code=422,
            detail="Both proposals are identical."
        )

    # Retrieve a shared set of historical deals
    # for a consistent before-and-after comparison.

    past_deals = recall_memory(
        request.original_draft,
        request.client,
        request.memory_level
    )

    try:

        result = simulate_proposal(
            client=request.client,
            original_draft=request.original_draft,
            improved_draft=request.improved_draft,
            past_deals=past_deals,
            memory_level=request.memory_level
        )

        for analysis in (
            result["historical_analysis"].values()
        ):

            attach_trust(
                analysis,
                request.memory_level
            )

        return result

    except Exception:

        log.exception("Proposal simulation failed")

        raise HTTPException(
            status_code=502,
            detail="Could not complete proposal simulation."
        )


# ==========================================
# WIN SCORE
# ==========================================


@app.post("/win-score")
def win_score(request: ScoreRequest):

    try:

        analysis = ai.analyze_draft(
            client=request.client,
            draft_text=request.draft_text,
            past_deals=[],
            memory_level=0
        )

        return {
            "analysis": analysis,
            "score": calculate_win_score(analysis)
        }

    except Exception:

        log.exception("Win score calculation failed")

        raise HTTPException(
            status_code=502,
            detail="Could not calculate proposal readiness."
        )


# ==========================================
# FRONTEND HOSTING
# ==========================================


frontend = memory.ROOT / "frontend"

if frontend.is_dir():

    app.mount(
        "/",
        StaticFiles(
            directory=frontend,
            html=True
        ),
        name="frontend"
    )
