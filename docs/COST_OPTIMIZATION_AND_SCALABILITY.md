# Saarathi: Cost Optimization & Scalability Strategy

The single biggest failure point of Generative AI applications in the non-profit sector is the **variable cost of inference**. If an NGO has to pay $0.02 every time a donor sends a WhatsApp message, the system is financially unviable.

Saarathi solves this through an aggressively optimized architectural pattern known as the **Intelligent Model Router (IMR)**, combined with strict Serverless Scalability on AWS.

---

## 1. The 4-Layer Intelligent Model Router (IMR)

Instead of sending every WhatsApp message to an expensive LLM, Saarathi cascades the request through layers of increasing intelligence (and cost).

| Layer | Technology | Handled Traffic | Inference Cost | Purpose |
|---|---|---|---|---|
| **L0** | Local Regex | ~40% | **$0.00** | Catches exact matches, common Hinglish ("haan", "ok", "nahi", "stop"). |
| **L1** | Scikit-Learn TF-IDF | ~30% | **$0.00** | A localized, CPU-bound ML model that classifies conversational variations of Yes/No/Defer/Question without hitting the cloud. |
| **L2** | LangChain (Nova Micro) | ~20% | **$0.0001** | *Strictly* activated when L1 detects a complex deferral. Uses the cheapest Bedrock model for JSON extraction. |
| **L3** | LangGraph (Claude Haiku) | ~10% | **$0.0010** | *Strictly* activated when L1 detects a Question. Provides conversational Q&A using a stateful graph. |

By catching 70% of traffic in L0 and L1, we drop the average cost per conversation from $0.02 to **$0.00015**.

---

## 2. L2 Extraction Categories (Token Compression)

When L1 routes a message to **L2 (LangChain)** for Deferral Extraction, we do not ask the LLM to write a summary. Generating text is expensive (Output Tokens cost more than Input Tokens).

Instead, we use `with_structured_output` (Pydantic schemas) to force the LLM to map the donor's message to one of **6 strict categorical enumerations**. 

**The L2 Deferral Categories:**
1. `medical` (e.g., Fever, Dengue, Antibiotics)
2. `travel` (e.g., Recently visited a malaria-endemic region)
3. `tattoo_piercing` (e.g., Got a tattoo within the last 6 months)
4. `recent_donation` (e.g., Donated blood 2 weeks ago)
5. `busy_unavailable` (e.g., Out of town, at work, in a meeting)
6. `other` (e.g., Undefined or edge-case reasons)

### Why this saves money:
- **Token Compression:** The LLM only outputs a 1-word enum (`"medical"`) instead of a 20-word sentence.
- **Analytics Indexing:** Because the categories are deterministic, we can build SQL Dashboards on the deferral reasons without ever needing an LLM to read or summarize the database later.

---

## 3. AWS Scalability & Infrastructure Economics

Saarathi is designed to run entirely on Serverless Infrastructure.

1. **Frontend (AWS Amplify)**
   - Scales infinitely via CloudFront CDN.
   - You only pay per GB of bandwidth. Static assets are cached at the edge.

2. **Backend Engine (AWS Lambda via Mangum)**
   - The FastAPI backend is containerized but can be deployed to AWS Lambda using the `Mangum` adapter.
   - **Scale to Zero:** At 3 AM when no donors are texting, the backend scales to 0 instances. You pay absolutely nothing. 
   - **Burst Scaling:** If an emergency pushes 5,000 notifications at once, Lambda parallelizes the workload instantly.

3. **Database (Amazon DynamoDB)**
   - Changing the env var `STORE_BACKEND=dynamo` flips the local SQLite to DynamoDB.
   - **On-Demand Capacity:** No provisioned instances. You pay fractions of a cent only when reading/writing a row.

4. **AI/LLM (Amazon Bedrock)**
   - Fully serverless API. No dedicated GPU instances (EC2/SageMaker) are required, avoiding thousands of dollars in monthly idle costs.

---

## Summary
Through Local ML routing (L1), Strict Output Schemas (L2), and AWS Serverless primitives, Saarathi is capable of running an entire regional NGO's donor coordination for **under $10 a month**.
