# Saarathi — Session Handoff
> Last updated: 2026-06-07. Pick up here in a new chat.

## What this project is
Blood-donation coordination cockpit. FastAPI backend (SQLite local, DynamoDB on AWS),
React+Vite frontend, WhatsApp automation via Twilio/Meta. Stack lives in `saarathi/`.
The venv used is `../raktsetu_final/.venv` (Python 3.13). Run with `./run.sh`.

---

## Changes made this session (all committed to working tree)

### 1. Bug fixes
| File | Fix |
|------|-----|
| `api/store.py:_need_row` | `IndexError: tuple index out of range` — changed `{k: row[k]…}` to `dict(zip(row.keys(), tuple(row)))` |
| `api/main.py:stats` | `KeyError: 'state'` — defensive `.get('state')` with `continue` on missing |
| `api/main.py:list_needs` | Same defensive `n.get('state')` guard |
| `api/main.py:twilio_receive` | Removed `python-multipart` dependency; parses form body with stdlib `urllib.parse.parse_qs`; always returns 2xx TwiML so Twilio never retries and floods logs |
| `api/main.py:wa_receive` | Removed duplicate `except` block |

### 2. Frontend UI fixes
| File | Fix |
|------|-----|
| `frontend/src/App.jsx` | Filter bug: state values normalised with `.trim().replace(/^.*\./, '')` to strip Python enum prefix |
| `frontend/src/App.jsx` | Per-card `↻` refresh button added (top-right of card header) |
| `frontend/src/App.jsx` | Stale-data error banner with Retry button when `/needs` polls fail |

### 3. Log spam / AWS cost fix
- `/stats` polling: **2500ms → 30 000ms** (was 50k Lambda invocations/day from dashboard alone)
- `/needs` polling: **3000ms → 30 000ms**
- `/ledger` polling: **5000ms → 60 000ms**
- Added `_SuppressPollFilter` to uvicorn access logger so `/stats`, `/needs`, `/ledger` don't spam terminal

### 4. NLU cascade — all 4 layers now functional
**Before:** L1 structurally dead (threshold 0.85, max conf ~0.20). L2 was keyword mock only.

| Layer | Status | What changed |
|-------|--------|--------------|
| L0 regex | was working | unchanged |
| L1 TF-IDF+LR | **dead → alive** | Retrained with `C=20` (conf now 0.6-0.8). Threshold `CLF_THRESHOLD` lowered from `0.85` → `0.55` in `.env` |
| L2 LLM | **mock → Groq live** | Added OpenAI-compatible backend in `api/comms/llm.py` using stdlib `urllib` (zero new deps). Auto-detects `gsk_` prefix → routes to `api.groq.com`. Fixed Cloudflare `User-Agent` block. |
| L3 triage | was working | unchanged |

**L2 prompt is now structured** — returns `intent + confidence + avail_date + defer_reason + defer_days + question_topic` as JSON. The `_sanitise_avail_date` helper resolves LLM date artifacts.

### 5. Date extraction — automatic, no manual work
- `api/comms/router.py`: new `_resolve_date()` replaces old `_extract_date()`.
  Handles: `"after 6 months"` → `+180d`, `"next year"` → `+365d`, `"in 3 weeks"` → `+21d`,
  Hindi: `"agle mahine"` → `+30d`, `"agle saal"` → `+365d`, plus absolute dates via dateutil.
- Deferral gazetteer also auto-sets `avail_date = today + defer_days`.
- L2 LLM returns `avail_date` as a proper ISO-8601 date.

### 6. Donor profile — auto-populated from chat
- New `donor_profile` table in SQLite (`donor_id`, `next_donation_date`, `last_donation_date`, `defer_reason`, `defer_days`, `total_donations`, `updated_at`).
- `store.upsert_donor_profile(donor_id, **kwargs)` — idempotent upsert.
- Engine (`api/orchestrator/engine.py:_process_reply`) writes profile after every reply.
- New REST endpoints: `GET /donor-profiles`, `GET /donor-profiles/{donor_id}`.

---

## Current `.env` key settings
```
LLM_BACKEND=grok             # uses Groq Cloud (gsk_ key)
CLF_THRESHOLD=0.55           # L1 threshold (was 0.85 = dead)
Grok_API=gsk_UZGP...         # Groq API key — may need refreshing
CHANNEL_BACKEND=live         # Twilio live WhatsApp active
WA_DEMO_PHONE_TO=whatsapp:+917995679946
```

---

## Known issues / next things to work on
1. **"available in 3 weeks"** → L0 fires YES (the word "available" is in `_YES` regex) instead of LATER. Avail_date is correctly computed but intent is wrong. Fix: move "available" out of `_YES` or add context-aware check.
2. **Donor profile `total_donations`** is not yet incremented — needs to be bumped when `CLOSED_LOGGED` state is reached in the engine.
3. **UI doesn't show donor profiles** — the `/donor-profiles` endpoint exists but no cockpit tab yet.
4. **L1 classifier seed data** is small (~43 examples). Grows automatically as real logs accumulate — retrain with `python -m ml.reply_clf` whenever you have 100+ real messages.
5. **LangChain/LangGraph** — discussed, decided against. The cascade is already a clean pipeline; LangChain would add 50+ transitive deps and Lambda cold-start cost. Current approach (stdlib urllib + structured JSON prompt) achieves the same result.

---

## How to run
```bash
cd saarathi
./run.sh          # starts backend :8000 + frontend :5173
# API docs: http://localhost:8000/docs
```
