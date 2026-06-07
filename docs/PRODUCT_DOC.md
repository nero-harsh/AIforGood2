# Saarathi: Complete Product Document

## 1. Executive Summary
**Saarathi** is an autonomous coordination engine designed to automate the multi-party conversation that turns a matched blood donor into a successful transfusion. 

By replacing ~15 manual steps (calling donors, checking eligibility, scheduling) with an intelligent state machine and a multi-tiered AI routing system, Saarathi allows the NGO volunteer to transition from a manual switchboard operator to an "air-traffic controller." The volunteer only intervenes when human judgment is explicitly required, driving operational costs down to fractions of a cent per conversation while maintaining strict data privacy.

---

## 2. The Core Problems Solved
1. **Coordination Fatigue**: The bottleneck in blood donation isn't finding matches; it's the manual labor required to call 10 people to find 1 willing donor.
2. **Donor Burnout**: Constantly asking the same people for blood leads to churn.
3. **Data Privacy**: Using cloud LLMs with raw health and personal data violates compliance and trust.
4. **API Costs**: Running every message through an expensive generative AI model is financially unsustainable.

---

## 3. Key Features & "WOW" Factors

### A. The Intelligent Model Router (IMR)
Saarathi uses a **4-Layer Cascade Model** that optimizes for cost, speed, and capability.
- **Layer 0 (Regex/Rules):** Handles "Yes/No/Stop" instantly for $0.
- **Layer 1 (Local SkLearn Classifier):** TF-IDF + Logistic Regression model for conversational variations ($0).
- **Layer 2 (LangChain + Bedrock):** Uses AWS Bedrock Nova Micro via LangChain's `with_structured_output` to perfectly extract complex deferral dates into a strict schema (~$0.0001).
- **Layer 3 (LangGraph AI Concierge):** A stateful conversational agent that intercepts donor questions (e.g., "Where is the hospital?") and answers them autonomously (~$0.001).
- **Layer 4 (Human Triage):** The ultimate fallback.

### B. Privacy Redaction Layer
Before ANY message is sent to an external LLM, it passes through a deterministic redaction engine. `My name is Nero and my phone is 99999999` becomes `My name is [DONOR] and my phone is [PHONE]`. This ensures DPDP/GDPR compliance.

### C. Predictive Churn ML Model
Saarathi includes a localized ML pipeline (`ml/churn.py`). It uses Logistic Regression to predict which donors are at high risk of burning out based on their donation frequency.

### D. 21-Day Autonomous Retention Nudge
A background scheduler actively monitors the donor database. If a donor is flagged with a **High Churn Risk**, the system waits until exactly 21 days before their next eligible donation date and autonomously dispatches a WhatsApp "retention nudge" to proactively re-engage them.

---

## 4. The 10-Step Autonomous State Machine
Every transfusion request is tracked as a "Need" through 10 deterministic states:
1. `NEED_RAISED`
2. `CANDIDATE_SELECTED` 
3. `AWAITING_APPROVAL` (The only required human touch—one tap to approve)
4. `DONOR_ASKED` 
5. `REPLY_PARSED` (Handled by the 4-Layer IMR)
6. `ELIGIBILITY_OK`
7. `SCHEDULED`
8. `BLOOD_BANK_NOTIFIED`
9. `DONATION_CONFIRMED`
10. `CLOSED_LOGGED`

Because the LLMs are restricted strictly to *parsing data* or *answering questions*, they can never independently trigger a physical state change. This makes Saarathi immune to prompt injection attacks that could accidentally dispatch blood.
