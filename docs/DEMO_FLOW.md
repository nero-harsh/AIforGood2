# Saarathi: Live Presentation Demo Flow

> **Preparation**: Before the presentation, run the data seeder to guarantee perfect demo conditions.
> Run: `python scripts/seed_presentation_data.py`
> This ensures you have 4 specific operations ready to show exactly how the AI routes.

---

## The Pitch Flow

### 1. The Core Problem
**Script:** 
> "Finding a matching blood donor isn't the real bottleneck anymore. The real pain is the manual coordination fatigue. A single transfusion requires a volunteer to perform 15 manual steps: calling, verifying eligibility, answering FAQs, and scheduling. This causes donor burnout and slows down critical medical timelines. Saarathi is our solution: a Zero-UI Autonomous Engine."

### 2. The Dashboard (Command Center)
**Action:** Show the Command Center. Point to the top right stats.
**Script:** 
> "This is a glass cockpit, not a data-entry tool. You can see the system is handling over 95% of interactions without touching an expensive LLM. We have 4 active operations currently paused in the `DONOR_ASKED` state. Let's see what happens when donors reply."

---

## 3. The Live AI Routing Demonstration

We built an "Intelligent Model Router" (IMR) that cascades WhatsApp replies to the cheapest, fastest layer capable of handling it.

### Scenario A: Layer 0 (Deterministic Fast-Path)
**Action:** On the **first** card in `DONOR_ASKED`, click "Inject Reply". Type exactly: `haan ok`
**Script:** 
> "The donor replied in Hinglish. Our Layer 0 Regex engine intercepts this. It classifies it as 'YES', updates the state to `ELIGIBILITY_OK`, and completely bypasses any generative AI. Cost: $0."

### Scenario B: Layer 3 (LangGraph AI Concierge)
**Action:** On the **second** card, click "Inject Reply". Type: `How much time will it take to donate?`
**Script:** 
> "Here, the donor asked a question instead of answering. Usually, bots break here and require manual volunteer intervention. However, Saarathi routes this to our **LangGraph AI Concierge**. The agent dynamically queries the hospital context and replies to the donor autonomously, keeping the operation alive without human help." *(Point to the card staying in `DONOR_ASKED` with the new outbound message).*

### Scenario C: Layer 2 (LangChain Structured Extraction + Privacy)
**Action:** On the **third** card, click "Inject Reply". Type: `My name is Nero, my phone is 9999999999. I had a severe fever so I can donate after 3 weeks.`
**Script:** 
> "This is a complex deferral. Before hitting the cloud, our **Privacy Layer** redacts my name and phone number. Then, it hits AWS Bedrock using **LangChain's Structured Output**. The LLM perfectly extracts the deferral reason ('severe fever') and calculates the exact date 3 weeks from now, writing it to the database cleanly without any hallucinated text."

---

## 4. Predictive Churn & Retention
**Action:** Click the **Directory** tab. Click **Donor Database**. Sort by Churn Risk.
**Script:** 
> "We embedded a Scikit-Learn Machine Learning pipeline that predicts Donor Burnout. You can see the 'HIGH' churn risk badges. Our engine actively monitors this. Exactly 21 days before a high-risk donor is eligible again, the system autonomously dispatches a personalized WhatsApp 'Retention Nudge' to re-engage them, actively fighting attrition."

## 5. Full Autonomy Mode (The Finale)
**Action:** Go back to the **Command Center**. Change the Top Navigation "Autonomy" toggle from `approve` to `auto`. 
**Action:** Run a simulation (or if there is a `NEED_RAISED` card, click Initiate).
**Script:** 
> "If we fully trust the system, we switch to Auto mode. The engine now ranks the donors, selects the best one, and dispatches the outreach immediately. The volunteer does absolutely nothing. The AI manages the entire conversation end-to-end. That is Saarathi."
