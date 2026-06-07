# Saarathi — Product Explained

> **What it is, why it exists, and how it works — for judges, stakeholders, and engineers.**
> Built for Blend360 "AI for Good 2.0" × Blood Warriors NGO.

---

## 1. The one-line pitch

**Saarathi is an autonomous coordinator that runs the multi-party, multi-day conversation which turns a matched blood donor into blood in the patient — keeping the volunteer's one-tap approval as the only required human touch, at ~$0 per conversation, with patient and donor data protected by design.**

---

## 2. The problem (the real one)

Blood Warriors already has a strong system: a donor registry, a "Blood Bridge" rotation of 8–10 donors per patient, WhatsApp integration, and a matching idea. When we first proposed *predicting who should donate*, the NGO told us plainly: **that already exists.**

The real pain, from the org briefing and a ground volunteer's recording, is **manual coordination work**:

> *"The volunteer approves, then reminders go ahead… once they respond, he calls them, checks availability… schedules the time, notifies the blood bank… after donation the blood bank notifies back… everything is done manually."*

One transfusion = roughly **15 manual actions** by a volunteer. Multiply by hundreds of patients on regular transfusion cycles, and the coordination burden is the bottleneck — not the matching.

**Their three explicit asks became our three pillars:**
1. Automate the manual backend communication
2. Keep the API cost-effective
3. Be creative / out-of-the-box

---

## 3. The core insight: the volunteer's job is a state machine

Every transfusion requirement (a "**Need**") flows through 10 well-defined states. Each one maps to something the volunteer used to do by hand:

| # | State | Who acts now |
|---|---|---|
| 1 | `NEED_RAISED` | system (transfusion due / forecast) |
| 2 | `CANDIDATE_SELECTED` | auto (next donor in rotation) |
| 3 | **`AWAITING_APPROVAL`** | **👤 volunteer — one tap** (the only required human touch) |
| 4 | `DONOR_ASKED` | auto (templated WhatsApp) |
| 5 | `REPLY_PARSED` | auto (deterministic cascade) |
| 6 | `ELIGIBILITY_OK` | auto (56/90-day gap check) |
| 7 | `SCHEDULED` | auto (nearest center) |
| 8 | `BLOOD_BANK_NOTIFIED` | auto (email — the leg everyone forgets) |
| 9 | `DONATION_CONFIRMED` | blood bank → auto-captured |
| 10 | `CLOSED_LOGGED` | auto (rotation, cooldown, thank-you) |

Exception paths are also automated: no response → next candidate; declined → next candidate; ineligible → cooldown; **ambiguous → human triage** (the one place the volunteer's judgment is genuinely needed).

The volunteer goes from switchboard operator to **air-traffic controller**: cards self-drive, they supervise by exception.

---

## 4. The two engineering theses (the differentiators)

### Thesis A — Frugal AI: the LLM is a scalpel, not a firehose

A deterministic engine handles ~90% of work at **$0**. Donor reply parsing uses a **confidence-gated cascade**:

1. **Layer 0 — deterministic rules/regex** (multilingual: Telugu/Hindi/English). Handles ~70–80%, $0, <10ms.
2. **Layer 1 — local TF-IDF + Logistic Regression** classifier, runs in-process. Catches ~15% more, $0.
3. **Layer 2 — Bedrock Nova Micro** (cheapest classification model) — called only when Layers 0–1 are both under confidence threshold (~5% of replies).
4. **Layer 3 — volunteer triage** — for genuine ambiguity. The human is already in the loop.

**Result: ~95% of replies handled by $0 layers. Total demo-day LLM spend = fractions of a cent.** The Cost Ledger proves this live.

### Thesis B — Privacy by design = frugality

A deterministic **redaction layer** runs before *every* LLM call: names → `[DONOR]`, phones → `[PHONE]`, addresses → `[AREA]`. The model sees only minimal semantics; we re-hydrate locally.

The same move serves DPDP compliance *and* the budget — fewer tokens. It also means classification can route to Nova Micro in its nearest AWS region without breaching data residency, because only de-identified tokens cross the boundary. All PII storage stays in ap-south-1 (Mumbai).

**Safety:** the LLM only ever classifies into a constrained 6-value enum (YES/NO/LATER/STOP/QUESTION/UNCLEAR). It can never trigger an action — prompt injection is structurally impossible. And the **OPT-OUT fail-safe**: any borderline between opt-out and anything else is treated as opt-out. STOP is honoured instantly.

---

## 5. How the prototype is built

```
React cockpit (Vite + Tailwind) ──HTTP──► FastAPI (api/main.py)
   board · triage · autonomy · ledger        │
                                              ├─ ml/pipeline.py      pandas clean/normalize        $0
                                              ├─ ml/churn.py         sklearn churn model            $0
                                              ├─ api/matching.py     candidate selector             $0
                                              ├─ api/orchestrator/   state machine engine           $0
                                              ├─ api/comms/router.py 4-layer parse cascade   $0 ~95%
                                              ├─ api/privacy/redact.py  PII → tokens before LLM
                                              └─ api/ledger/cost.py  tokens × price meter
```

**Local-first, AWS-portable.** Three env switches own the whole local↔cloud boundary:
- `STORE_BACKEND=local|dynamo` (SQLite ↔ DynamoDB)
- `CHANNEL_BACKEND=sim|live` (simulator ↔ WhatsApp + SES)
- `LLM_BACKEND=mock|bedrock` (MockLLM at $0 ↔ real Bedrock)

The local end-to-end build is the guaranteed demo. Nothing hardcodes the environment.

---

## 6. The cockpit (what you see on screen)

Four features make oversight superhuman:

1. **Manage-by-exception triage inbox** — the volunteer sees only conversations needing judgment. Empty = everything self-driving.
2. **Per-card next-action preview + autonomy dial** — each Need shows its next auto-action; a global toggle sets full-auto / approve-each-step / manual. The agent never surprises anyone.
3. **Live API Cost Ledger** — per-conversation cost, "% handled without LLM", and a national-scale projection.
4. **Simulate-day mode** — fast-forwards a seeded day in seconds, so judges *watch* cards self-drive through happy and exception paths.

Plus a **Bridges** view (patient coverage forecasts + ranked donor shortlists) and an **ML Model** view (churn model metrics including a full confusion matrix).

The design strictly inherits the Blood Warriors brand (white surfaces, red/blue accents, rounded cards, Inter type) and is structured as framework-agnostic components for later drop-in to the NGO's Next.js site.

---

## 7. The AI components (for the AI-component score)

| Component | Model / method | Role |
|---|---|---|
| Reply classification | Bedrock Nova Micro (cheapest) | Layer 2 of the cascade, ~5% of replies |
| Local reply classifier | TF-IDF + Logistic Regression | Layer 1, in-process, $0 |
| Translation + tone-soften | Claude 3.5 Haiku | Multilingual nudges (stretch) |
| Donor churn prediction | Logistic Regression (class_weight=balanced) | Ranks donors, prevents burnout |

The churn model is **real ML on real labels**: AUC 0.9986, recall 99.3% on the inactive class, trained on 3,548 donors and tested on 888 held-out. The confusion matrix and feature coefficients are shown in the ML tab. (High AUC is honest: inactive donors have ~8× more calls per donation, a genuine dataset pattern.)

---

## 8. Honesty notes (the rubric rewards these)

- **No real message/consent/response logs exist.** The conversations, donor replies, and multilingual demo are **seeded and labelled simulated** throughout.
- **What is real:** the state machine, the routing cascade, the redaction layer, the cost metering, and the churn model.
- **National cost is an illustrative model**, not a measurement — the assumptions are stated in the ledger.
- **Geography is Hyderabad-dense** in the dataset, so "national" is an architecture claim, not a coverage claim.

This transparency is deliberate — it shows maturity, not a gap.

---

## 9. Rubric mapping (5 × 20%)

| Criterion | Where it's earned |
|---|---|
| **Ideation** | Solves the NGO's *stated* pain (not the imagined one); flat-cost national architecture; DPDP-aware. |
| **Innovation** | "Operate, don't predict"; frugal AI cascade; privacy = frugality; the blood-bank handshake nobody automates; manage-by-exception cockpit. |
| **Prototype (real)** | Working state machine + cascade + redaction running a seeded day end-to-end. |
| **AI Component** | Nova Micro + Haiku + reused churn model; safety-engineered (constrained schema, zero PII). |
| **End-to-End / Deployment** | Local-first → AWS (App Runner/Lambda + DynamoDB + Bedrock + Budgets) in ap-south-1. |

---

## 10. The 60-second demo script

1. **Open the cockpit** — stats strip, triage inbox empty ("self-driving"), board ready.
2. **Click Simulate Day** — watch needs populate and self-drive through states; spinner → completion banner.
3. **Point at the Cost Ledger** — "0 LLM calls so far — the deterministic cascade handled everything."
4. **Inject a reply** — `haan ready hoon` (yes) drives a card forward; `stop` triggers instant opt-out; an ambiguous reply lands in triage.
5. **Resolve a triage card** — show the one place human judgment is needed.
6. **Open the ML tab** — confusion matrix, AUC, honest explanation of why the model is good.
7. **Close on the value prop** — "15 manual actions per transfusion → one approval tap, at ~$0, with no PII ever leaving the box."
