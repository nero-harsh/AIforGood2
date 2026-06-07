# Saarathi — Volunteer Operator Guide

> **For NGO volunteers using the Saarathi cockpit to supervise automated blood donation coordination.**

---

## What Saarathi does

When a thalassemia patient needs a blood transfusion, a volunteer used to spend the whole day manually: calling donors, chasing replies, coordinating with the blood bank. Saarathi runs that entire conversation automatically — finding the right donor, sending a WhatsApp message, parsing their reply, scheduling, and notifying the blood bank.

**Your job** collapses to one thing: approve a message before it goes out. Everything else is automated. The cockpit shows you what's happening and lets you step in whenever you want.

---

## The three tabs

### Cockpit (default)

This is where you work. It shows you every active transfusion need ("Need") and what state it's in.

**Stats strip** at the top shows at a glance:
- How many Needs are active and awaiting work
- How many need your judgment (triage)
- How many are waiting for blood-bank confirmation
- What percentage of replies were handled without LLM (target: >95%)

**Triage Inbox (left column)** shows only the cards that need your attention — when a donor's reply is ambiguous or unusual, the engine pauses and waits for you to classify the intent. When this box is empty ("All healthy — self-driving"), everything is running automatically.

**Needs Board (right column)** shows all active needs. Use the filter tabs (Active / Triage / Closed / All) and the sort dropdown to find what you need:
- **State priority sort** (default): urgent needs first — triage, then awaiting approval, then in-progress
- **Due date sort**: needs with the nearest transfusion date first
- **Blood group sort**: group by blood type

### Bridges

Each "Bridge" is a patient enrolled in the thalassemia program — someone who needs regular transfusions. This tab shows every bridge with a 30-day coverage forecast:

- **Critical** (red): fewer than 50% eligible donors available — needs attention
- **Watch** (amber): coverage is thin — monitor
- **Safe** (green): healthy coverage

Select a bridge to see:
- Why its tier was assigned
- Ranked shortlist of matching donors (scored by proximity, willingness, and fairness — donors who've been asked too many times are flagged)

### ML Model

Shows the churn prediction model that powers donor ranking. Key metrics:

- **AUC 0.9986** — excellent separation between active and inactive donors
- **Recall 99.3%** — the model catches nearly all donors who are going inactive (only 1 false negative in the test set)
- **Confusion matrix** — full breakdown of predictions vs actual labels
- **Top features** — what drives the prediction (call frequency, donation recency, etc.)

The churn score feeds directly into the Bridges tab — high-churn-risk donors are ranked lower and flagged to prevent burnout.

---

## Working a Need card

Each card in the Needs Board represents one transfusion requirement. Here's what the buttons do:

| Button | When it appears | What it does |
|---|---|---|
| **▶ Initiate outreach** | Need just raised | Triggers donor ranking and candidate selection |
| **✓ Approve send** | Message ready to go | Sends the WhatsApp ask to the selected donor |
| **Skip candidate →** | Waiting for approval | Skips this donor, picks the next best match |
| **I'll handle this** | Waiting for approval | Puts the Need in manual mode — you take over |
| **💬 Inject donor reply** | Message sent, waiting | Simulates a donor reply (for demo / testing) |
| **Timeout** | Message sent, waiting | Marks the donor as no-response, tries next |
| **🩸 Bank confirmed** | Donation scheduled | Marks the blood bank received the donation |
| **✗ Rejected** | Bank waiting | Bank rejected — logs and closes |
| **✓ YES / ✗ NO / Later** | In triage | Resolves an ambiguous donor reply manually |

**Transition history** at the bottom of each card shows the last 6 state changes — useful for debugging or understanding what happened.

---

## Autonomy modes

The **Autonomy** toggle in the top bar controls how much the engine does without waiting for you:

| Mode | Behavior |
|---|---|
| **Auto** | Engine advances every step automatically — no approval needed |
| **Approve** | Engine pauses at step 3 (before sending the WhatsApp message) — you approve each outreach |
| **Manual** | Engine pauses at every transition — full control |

For a live demo, **Approve** mode is recommended: you see everything happening and can intervene at any point, but the system still does 95% of the work.

---

## Simulate Day

The **▶ Simulate Day** button in the top bar runs a scripted scenario through the full state machine in ~5 seconds. It drives seeded needs through the happy path (YES reply → donation) and exception paths (NO → next candidate, ambiguous → triage).

After simulation completes:
- The board populates with needs at various states
- The cost ledger shows "0 LLM calls" (cascade handled everything)
- A result banner appears at the top of the cockpit showing what was driven

Click **✕ Clear results** to dismiss the banner and reset the view. The data in the database persists until you restart the backend.

---

## Cost Ledger

Expand the **Cost Ledger** at the bottom of the Cockpit tab to see:
- Total API spend to date (should be near $0.0000 in demo mode)
- Cost per conversation
- Percentage of replies handled by the $0 deterministic layers
- National projection (illustrative model — assumes this cost × national scale)

The design goal: ~95% of donor replies are classified by regex + a local TF-IDF model at zero cost. Only genuinely ambiguous replies hit Bedrock Nova Micro — and those are de-identified before the call.

---

## Privacy and safety

- **No PII crosses any LLM boundary.** Before any Bedrock call, names become `[DONOR]`, phones become `[PHONE]`, addresses become `[AREA]`.
- **STOP is always honoured immediately.** Any reply containing opt-out intent triggers the consent ledger — that donor is never contacted again.
- **The LLM can only classify, never act.** It returns one of six enum values (YES/NO/LATER/STOP/QUESTION/UNCLEAR) into a validated schema. It cannot trigger any action directly — prompt injection cannot make it do anything.
- **All simulated data is labelled.** The conversations, replies, and donor interactions in the demo are seeded and annotated as simulated throughout the codebase and UI.

---

## Keyboard shortcuts

| Key | Action |
|---|---|
| `Tab` | Move between buttons on a card |
| `Enter` / `Space` | Activate focused button |
| `Enter` in reply box | Submit donor reply |
| Expand "N transitions ▸" | Click to view state history |

---

## FAQ

**Nothing shows on the board — what do I do?**
Click **▶ Simulate Day**. The database starts empty; simulation seeds needs and drives them through the state machine.

**The triage inbox has a card — what do I do?**
Read the card's "Next action" section to understand what the donor said. Pick the correct intent: YES (willing to donate), NO (declined), or Later (wants to defer).

**A card is stuck in DONOR_ASKED — why?**
The engine is waiting for the donor's reply. In the demo, click **💬 Inject donor reply** and type something like `haan ready hoon` (yes, ready), `nahi` (no), or `stop` to drive it forward.

**How do I restart cleanly?**
Stop the backend (`Ctrl+C` in the terminal that's running `run.sh`), delete `saarathi.db`, and restart. The database re-seeds on next run.

---

## Local WhatsApp Testing (live Twilio)

Use this section when `CHANNEL_BACKEND=live` and Twilio is wired up. It tests the full cascade — real messages in, real replies out.

### Setup checklist

Before running any test:
- [ ] ngrok is running: `ngrok http 8000`
- [ ] Twilio webhook is set to `https://<your-ngrok-url>/whatsapp/twilio` (HTTP POST)
- [ ] Your phone has joined the Twilio sandbox (WhatsApp → `+14155238886` → send the join phrase once)
- [ ] `CHANNEL_BACKEND=live` in `.env`
- [ ] `./run.sh` is running and backend is healthy (`curl http://localhost:8000/stats` returns JSON)

### How each test works

1. Cockpit (`http://localhost:5173`) → find a `NEED_RAISED` card → click **▶ Initiate outreach** → click **✓ Approve send**
2. Your phone (`WA_DEMO_PHONE_TO`) receives a WhatsApp message from `+14155238886`
3. Reply with the phrase from the table below
4. Watch the board update + check the Cost Ledger

The backend terminal logs the layer used after each reply:
```
[WA webhook] routing "haan ready hoon" → need xyz123
[cascade] intent=YES layer=0 conf=0.95
```

---

### Layer 0 — Regex / Keyword ($0, no model, ~2s)

These match the hardcoded multilingual regex directly. Board advances within 3 seconds. Cost Ledger stays at **0 LLM calls**.

| Reply from phone | What it tests | Expected result |
|---|---|---|
| `yes` | L0 YES (English) | → DONOR_CONFIRMED |
| `haan ready hoon` | L0 YES (Hindi) | → DONOR_CONFIRMED |
| `nahi kar sakta` | L0 NO (Hindi) | → FAILED, next donor tried |
| `baad mein karunga` | L0 LATER | → DONOR_ASKED (snoozed) |
| `mujhe fever hai` | L0 NO + medical defer | → FAILED, audit shows `defer_reason=fever, defer_days=7` |
| `stop` | L0 OPT-OUT (runs before all layers) | → FAILED instantly, donor permanently blacklisted |

> Run the `stop` test **last** — it permanently removes that donor from your dataset.

---

### Layer 1 — TF-IDF Classifier ($0, local model, ~2s)

These phrases don't match any L0 regex keyword so they fall through. The trained LogReg classifier catches them. Still **0 LLM calls**.

| Reply from phone | Why L0 misses it | Expected intent |
|---|---|---|
| `I think I can manage it` | no yes/haan/ok keyword | YES |
| `not really possible for me` | no nahi/nope keyword | NO |
| `let me check with my family` | no baad/later exact keyword | LATER |
| `sounds doable` | no regex match | YES |

---

### Layer 2 — Bedrock Nova Micro (~$0.000035/call)

With `LLM_BACKEND=mock` (the default), L2 uses the mock classifier — free and keyword-based. To test real Bedrock, flip `LLM_BACKEND=bedrock` and ensure AWS credentials are set.

For demo purposes, leave `LLM_BACKEND=mock`. The cost ledger will correctly show $0 because mock is used. These replies exercise the L2 routing path:

| Reply from phone | Why it reaches L2 | What happens |
|---|---|---|
| `theek lagta hai shayad` | ambiguous, low L1 confidence | mock: UNCLEAR → L3 triage |
| `🙏` | emoji only, no text tokens | UNCLEAR → volunteer queue |
| `acha` | single ambiguous word | may hit L1 or fall to L2/L3 |

---

### Layer 3 — Volunteer Triage ($0, human fallback)

When all layers fail to reach a confident intent, the need moves to `NEEDS_TRIAGE` and appears in the Triage Inbox (left column).

| Reply from phone | Expected result |
|---|---|
| `xyzqwerty123!!` | UNCLEAR → NEEDS_TRIAGE card appears in triage inbox |
| *(no reply for 24h)* | Timeout → FAILED (`REPLY_TIMEOUT_HOURS=24`) |

---

### Suggested test order

1. `haan ready hoon` — confirm the full WhatsApp roundtrip works end to end
2. `nahi kar sakta` — see the cascade fail a need and move to next donor
3. `I think I can manage it` — verify L1 catches it (check backend log for `layer=1`)
4. `xyzqwerty123!!` — watch the NEEDS_TRIAGE counter increment on the board
5. `mujhe fever hai` — verify medical deferral is logged in audit
6. `stop` — see instant blacklist (**do this last**)

---

### Reading the Cost Ledger after tests

After running L0 and L1 tests only, Cost Ledger should show:
- **LLM calls: 0**
- **AI cost: $0.0000**
- **% handled without LLM: 100%**

This is the frugal AI thesis in action — regex and a 2 KB local model handled everything.
