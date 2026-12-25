# Hang Up, Margaret!

A phone scam simulator with an AI guardian that steps in **before** the money moves.

Margaret is 74. Her phone rings, and a scammer says her computer has a virus. Several AI agents play out the call live on screen: one is the scammer, one is Margaret, and one is the Guardian, who hears every line before she can answer it.

**Why:** Americans over 60 reported about [$7.75 billion in fraud losses in 2025](https://www.aarp.org/money/scams-fraud/fbi-ftc-report-2025-losses.html). A scam works because the victim is alone on the phone. This project explores what changes when somebody is listening with them.

## What it does

- **Watch a call.** Pick a scam or an honest caller, pick Margaret's mood, and switch the Guardian on or off. An agent map lights up to show who is working.
- **Answer it yourself.** You play Margaret. The caller may be a scammer or may be honest, and you find out at the end which clues you missed.
- **Results.** Compares calls with and without the Guardian, and lists the most common tricks.

## How it works

```mermaid
flowchart LR
    C[Caller speaks] --> R[Fixed rules]
    R --> G[Guardian]
    G -- only when worried --> H[Scam expert]
    H --> D{decide}
    G --> D
    D -- allow or watch --> M[Margaret answers]
    M --> C
    D -- stop --> W[Warn Margaret and write to her family]
    W --> X[Decoy keeps him busy and collects evidence]
```

1. The **Director** runs the call in turns and announces events. The screen, the database and the terminal all listen to the same events.
2. The **Guardian** reads each line. Fixed rules in plain code look for red flags, and the AI gives a risk score.
3. The **Link checker** inspects any web address. If the Guardian is worried, he also asks the **Scam expert**, who looks up similar calls in `app/data/call_notes.json` before answering (RAG with TF-IDF search).
4. **Code makes the final decision, not the AI.** Some requests, like gift card numbers, always stop the call. In every other case the AI needs a second witness: a red flag, a bad link, or the expert.
5. After a stop, the **Family alert** writes to Margaret's daughter, and the **Decoy** takes the phone to waste the scammer's time and collect evidence.

## Run it

You need Python 3.12 or newer, and [Ollama](https://ollama.com) with a model:

```
ollama pull qwen3:8b
python -m venv venv
venv\Scripts\activate        # on Mac or Linux: source venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app
```

Then open http://localhost:8000. Calls are saved in a SQLite file, so there is no database to set up.

**On Windows, the easy way:** install Python and Ollama, run `ollama pull qwen3:8b` once, then double-click `start.bat`. It sets everything up and opens the page.

**In the terminal:** `python play.py refund lonely --alone`

**With Docker and PostgreSQL:** `docker compose up --build` (Ollama still runs on your own computer)

## No strong computer? Use a hosted AI

Copy `.env.example` to `.env`, then set `AI_PROVIDER=online` and `ONLINE_API_KEY`. It is written for OpenRouter, and only `app/ai_model.py` knows the difference.

For a public website, also set:

- `CALLS_PER_VISITOR_PER_DAY` and `CALLS_PER_DAY`, so that nobody can use up your credit. Set a spending limit with the AI provider too.
- `VISITOR_SALT` to a long random text. Visitor addresses are scrambled with it and never stored.
- `FORWARDED_ALLOW_IPS=*` if your host puts its own proxy in front of the app. Otherwise all visitors look like one person.

Run a single copy of the app, because the count of live calls is kept in memory.

## Tests

```
pip install -r requirements-dev.txt
pytest
```

The tests use a fake AI, so they take a few seconds and don't need Ollama. To run them on PostgreSQL, set `TEST_DATABASE_URL` to an empty database.

## How good is the Guardian?

Tested on 40 scripted calls that were not used while building him, with `qwen3:8b`:

| | Guardian | Fixed rules alone |
|---|---|---|
| Scams caught before Margaret answered the final request | **19 of 20** | 6 of 20 |
| False alarms on honest calls | **0 of 20** | 0 of 20 |

The one he missed was a caller offering a free back brace and asking for a Medicare number. He was suspicious, but not sure enough.

This is a small test with short, scripted calls, not real recordings, so real calls would be harder. Run it yourself with `python -m evaluation.run unseen`. The calls are in `evaluation/calls.json`, and every result is in `evaluation/results_unseen.json`.

## The files

| File | Job |
|---|---|
| `app/ai_model.py` | Talks to the AI, on this computer or online |
| `app/callers.py` | The scams and the honest callers, step by step |
| `app/characters.py` | Caller, Scammer, Margaret and Decoy, all built on one `Character` class |
| `app/rules.py` | Red flags in plain code |
| `app/guardian.py` | The Guardian and the final decision |
| `app/helpers.py` | Scam expert, link checker and family alert |
| `app/stages.py` | The state machine: where the call is and how far the scam has gone |
| `app/director.py` | Runs a call turn by turn |
| `app/practice.py` | Practice mode |
| `app/safety.py` | Removes real brands, numbers and websites from what the scammer says |
| `app/models.py`, `app/storage.py` | The tables, saving calls, and the SQL for the results page |
| `app/limits.py` | Limits for a public website |
| `app/main.py` | The web server |
| `start.py`, `start.bat` | Open Ollama, the website and the browser together |
| `play.py` | Watch a call in the terminal |

## Limits

- It is a simulation. It never listens to real phone calls.
- The phone numbers and websites are made up, using numbers and names that are reserved for fiction.
- The search matches words, not meaning, so a scam described in completely new words may not find its note.
- The Guardian makes mistakes. He is a study project, not a safety product.

If you get a call like this, hang up, and phone someone you trust on a number you already have. In the US, you can report it at [ReportFraud.ftc.gov](https://reportfraud.ftc.gov).
