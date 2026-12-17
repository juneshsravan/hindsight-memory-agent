# DealScar

**An AI agent that learns why your company wins or loses deals.**

> Other tools write your proposal. DealScar remembers why you lost the last one.

Built for the "AI Agents That Learn Using Hindsight" hackathon.

## The problem

Small web and IT agencies send many proposals. When one is rejected, the reason is rarely written down. The next person to write a proposal repeats the same mistake, and the company loses again.

## Our solution

DealScar checks a proposal **before** it is sent. It remembers past proposals and their results, then:

- warns when a new draft repeats a mistake that lost an earlier deal
- shows the old deal as proof
- suggests a fix
- shows how far each lesson can be trusted

## How we use Hindsight memory

| Step | Hindsight action | What happens |
|---|---|---|
| A deal is won or lost | **Retain** | The proposal, result, weakness and reason are saved |
| A new draft is checked | **Recall** | Similar past deals are found |

Each memory keeps the ID of its original deal. The app uses that ID to show the real line from the old deal.

### Seeing the agent learn

The same draft can be checked at three memory levels:

| Level | What the agent knows | Hindsight bank |
|---|---|---|
| 0 | Nothing, so it gives general advice without proof | none |
| 5 | The first 5 deals | `dealscar-5` |
| 20 | All saved deals | `dealscar-20` |

### Lesson trust level

Not every lesson is equally reliable, so each one gets a score:

| Event | Score |
|---|---|
| Lost deal, and the client gave the reason | +1 |
| Lost deal, and the reason is an AI guess | +0.5 |
| Deal won even though it had the same weakness | -1 |

A score of 4 or more is **strong**, 2 to below 4 is **medium**, and below 2 is **weak**.

## How it works

```
Draft -> Hindsight recalls similar deals -> Groq AI compares them
      -> the backend removes warnings it cannot prove
      -> trust level is added -> the user sees the warning, proof and fix
```

AI can make things up. The backend therefore removes a warning if the quoted line does not exist in the draft or in the old deal.

## Tech stack

- **Backend:** Python, FastAPI
- **Memory:** Hindsight Cloud
- **AI model:** `openai/gpt-oss-120b` on Groq
- **Frontend:** HTML, CSS, JavaScript

## Run it on your computer

**1. Install the packages**

```bash
python -m pip install -r requirements.txt
```

**2. Add your keys.** Create a file named `.env` in the main folder:

```
GROQ_API_KEY=your-groq-key
HINDSIGHT_API_KEY=your-hindsight-key
HINDSIGHT_BASE_URL=https://api.hindsight.ai
```

**3. Load the sample deals into memory**

```bash
cd backend
python seed.py
```

**4. Start the app**

```bash
python -m uvicorn main:app --reload
```

Open `http://localhost:8000` for the app, or `http://localhost:8000/docs` to test the API.

## API

| Method | Address | Purpose |
|---|---|---|
| GET | `/deals` | List all past deals |
| POST | `/add-deal` | Save a past deal to memory |
| POST | `/check-draft` | Check a new proposal |

## Project structure

```
backend/
  main.py      API and warning checks
  memory.py    Hindsight, deals file and trust levels
  ai.py        Groq prompt
  seed.py      Loads the deals into Hindsight
data/
  deals.json   Sample deals
frontend/      The app screens
```

## About the data

All clients, proposals and results in this project are **invented for the demo**. They do not describe real companies.

## Limits

- The sample data is small, so trust levels are a guide and not a prediction.
- The app checks five weaknesses: security, timeline, pricing, support plan and similar work.

## Future scope

- **Client DNA:** remember each client's preferences
- **Two-Minute Debrief:** ask three quick questions after every result
- **Proposal Simulator:** the AI acts as the client and raises objections
- **Win chance:** Low, Medium or High, with evidence
- **Should We Even Apply?:** warn about deals that do not suit the company

## Team

- A. Junesh Sravan: backend and Hindsight memory
- J. Amulya Lakshmi: AI prompts and data
- B. Jothishna Singh: frontend
- A.Vagdevi : testing at different memory levels
- J.Aswin: demo preparation and judge Q&A