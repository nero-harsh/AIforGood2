# Saarathi: Architecture & ML Deep Dive

## 1. Technology Stack
- **Frontend**: React 19, Vite, Tailwind CSS, React Router, Framer Motion.
- **Backend API**: Python 3.11, FastAPI.
- **AI/LLM Routing**: LangChain, LangGraph.
- **Data & ML**: Pandas, Scikit-Learn.

## 2. AWS Deployment Strategy (Cost Optimized)
Saarathi is engineered to run heavily on the AWS Free Tier and scale serverlessly.
- **Frontend (AWS Amplify):** Provides a global CDN and seamless CI/CD.
- **Backend (AWS App Runner / Lambda):** The provided `Dockerfile` allows deployment on App Runner for a managed container experience, or via AWS Lambda (using Mangum) to ensure costs scale to absolute zero when idle.
- **Database (Amazon DynamoDB):** The system completely decouples state from the local disk. Setting the environment variable `STORE_BACKEND=dynamo` flips the application to use Amazon DynamoDB for lightning-fast, serverless NoSQL state management.
- **AI Inference (Amazon Bedrock):** All LLM calls run through Bedrock.
  - *Amazon Nova Micro:* Used for structured LangChain extraction (costs ~ $0.0001 per call).
  - *Anthropic Claude Haiku:* Used for generative Q&A via LangGraph.

## 3. Machine Learning Models

### A. The Predictive Churn Model
- **Algorithm**: Logistic Regression (Scikit-Learn).
- **Features Used**: `total_donations`, `days_since_last_donation`, `days_since_first_donation`, `donation_frequency`.
- **Purpose**: Evaluates historical donor behaviors to calculate a `p_churn` (probability of churning). 
- **Action**: Donors with a `p_churn > 0.6` are flagged as HIGH risk. The engine actively deprioritizes them in regular ranking queues and triggers the 21-Day Autonomous Retention Nudge.

### B. The Conversational Routing Model (Layer 1)
- **Algorithm**: TF-IDF Vectorizer + Logistic Regression.
- **Purpose**: Acts as Layer 1 of the Intelligent Model Router (IMR). It catches basic conversational intent variations (e.g., "I can't make it today") that the strict Layer 0 Regex misses, saving the NGO from hitting the Bedrock LLM.
