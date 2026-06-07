# Saarathi — Deployment & Live Demo Guide

> **Who this is for:** you, setting up Saarathi for the hackathon jury demo.
> No prior AWS or Twilio experience assumed. Every command is copy-paste ready.

---

## Part 1 — Live WhatsApp via Twilio sandbox

**What you get:** real WhatsApp messages sent from a Twilio sandbox number to your phone (and jury phones). Replies flow back through Saarathi's cascade. Works locally — no AWS needed for this part.

**Time:** about 15 minutes.

---

### 1.1 — Create a Twilio account

1. Go to **twilio.com** → click **Sign up free**.
2. Verify your email and phone number (Twilio requires this).
3. Once inside the console, look at the top of the page for **Account Info**. Copy:
   - **Account SID** — looks like `ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx`
   - **Auth Token** — click the eye icon to reveal it

Keep this tab open.

---

### 1.2 — Join the WhatsApp sandbox

This is the one step every phone that will *receive* messages needs to do.

1. In Twilio Console, left sidebar → **Messaging → Try it out → Send a WhatsApp message**.
2. You'll see a screen with:
   - The sandbox number: **+1 415 523 8886** (this is fixed for all Twilio accounts)
   - A join phrase like: **join silver-tiger** (yours will be different words)
3. **From your own phone**, open WhatsApp, message `+14155238886`, and send exactly that join phrase.
4. You'll receive a confirmation message back. You're in.
5. Repeat for each jury member's phone — they each send the same join phrase to the same number.

> **Why:** Twilio's sandbox only allows messages to phones that have opted in. This is the opt-in step. In production you'd use a real WhatsApp Business number with no such restriction.

---

### 1.3 — Configure your `.env` file

```bash
# In the saarathi/ directory:
cp .env.example .env
```

Open `.env` in any text editor and fill in these values (leave everything else as-is for now):

```
# The 3 switches that matter for local WhatsApp demo:
CHANNEL_BACKEND=live
STORE_BACKEND=local
LLM_BACKEND=mock

# Twilio credentials from Step 1.1:
WA_PROVIDER=twilio
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_WA_FROM=whatsapp:+14155238886

# Your phone (or the jury lead's phone) in this exact format:
WA_DEMO_PHONE_TO=whatsapp:+91XXXXXXXXXX
```

**About `WA_DEMO_PHONE_TO`:** The donor CSV has no real phone numbers. This setting redirects every outbound WhatsApp message to one real phone so you can actually show a live message arriving. Any reply from that phone is automatically routed to the active coordination need on the board.

---

### 1.4 — Install Twilio SDK

```bash
cd saarathi/
.venv/bin/pip install twilio
```

---

### 1.5 — Expose your backend with ngrok

Twilio needs to reach your laptop to deliver incoming replies. ngrok creates a public HTTPS tunnel to your local server.

```bash
# Install ngrok (if not already):
brew install ngrok

# Sign up at ngrok.com (free), then run this once:
ngrok config add-authtoken <your-ngrok-token>

# Start the tunnel — run this in a separate terminal and keep it open:
ngrok http 8000
```

You'll see something like:

```
Forwarding   https://a1b2c3d4.ngrok-free.app -> http://localhost:8000
```

Copy the `https://...ngrok-free.app` URL. You'll need it in the next step.

> **Important:** the free ngrok URL changes every time you restart ngrok. For the demo day, start ngrok once and don't close it. If it dies, restart and re-paste the URL into Twilio (Step 1.6).

---

### 1.6 — Register the webhook URL in Twilio

1. Back in Twilio Console → **Messaging → Try it out → Send a WhatsApp message**.
2. Scroll down to **Sandbox settings**.
3. In the field **"When a message comes in"**, paste:
   ```
   https://a1b2c3d4.ngrok-free.app/whatsapp/twilio
   ```
   (replace with your actual ngrok URL)
4. Make sure the method dropdown says **HTTP POST**.
5. Click **Save**.

---

### 1.7 — Start the app and test

```bash
# In the saarathi/ directory:
./run.sh
```

Open the cockpit at **http://localhost:5173**.

**Test flow:**

1. The board starts empty. Click **▶ Simulate Day** in the top bar — this populates needs (they'll use sim channel, not WhatsApp).
2. For a real WhatsApp send, find any need in `NEED_RAISED` state → click **▶ Initiate outreach** → click **✓ Approve send**.
3. Watch `WA_DEMO_PHONE_TO` — a WhatsApp message arrives: *"Hi! A patient in your blood bridge needs support…"*
4. Reply `yes` from that phone.
5. Watch the board — the need should advance from `DONOR_ASKED` to the next state within a few seconds.
6. Open **Cost Ledger** at the bottom of the cockpit → it shows `0 LLM calls`.

**To test opt-out:** reply `stop` from the phone. The need immediately fails. The audit log records it. That donor will never be contacted again.

---

### Troubleshooting (local WhatsApp)

| Problem | Fix |
|---|---|
| Message sends but reply doesn't advance the board | Check ngrok is still running. Check `WA_DEMO_PHONE_TO` format — must include `whatsapp:` prefix exactly, e.g. `whatsapp:+919XXXXXXXXX` |
| Board doesn't update after reply | Wait 3–5 seconds — the board polls every 2.5 s. If still stuck, the need may already have advanced past `DONOR_ASKED` |
| Twilio says "Sandbox number not enabled" | The phone hasn't done the join step (1.2). Each recipient phone must send the join code once |
| "Auth" error in backend logs | Double-check `TWILIO_ACCOUNT_SID` and `TWILIO_AUTH_TOKEN` — no extra spaces |
| ngrok URL not working | Free tier URLs expire after 2 hours of inactivity. Restart ngrok and re-paste the URL in Twilio |

---

## Part 2 — AWS deployment

**What you get:** the full app running in AWS (App Runner + DynamoDB), reachable from any browser, with Twilio routing replies to the cloud URL instead of ngrok.

**Time:** about 25 minutes (most of it is waiting for App Runner to start).

**Cost for the demo day:** ~$0.52. Well inside the $40 cap.

---

### 2.1 — Install prerequisites

```bash
# AWS CLI
brew install awscli

# Verify Docker is running:
docker info
```

---

### 2.2 — Configure AWS credentials

If you haven't done this before:

```bash
aws configure
```

It will ask for:
- **AWS Access Key ID** — from IAM → Users → your user → Security credentials → Create access key
- **AWS Secret Access Key** — shown once at creation time
- **Default region** — type `us-east-1`
- **Output format** — type `json`

Verify it worked:
```bash
aws sts get-caller-identity
# Should print your account ID and user name
```

---

### 2.3 — Enable Bedrock models (do this before deploying)

Bedrock models need to be explicitly enabled in your account — they're not on by default.

1. AWS Console → search for **Amazon Bedrock** → open it.
2. Left sidebar → **Model access** → **Manage model access**.
3. Enable these two:
   - **Amazon Nova Micro** (for reply classification — the $0 layer)
   - **Anthropic — Claude Haiku** (for multilingual tone, stretch feature)
4. Click **Save changes**. Takes 0–5 minutes.

---

### 2.4 — Set up SES for blood-bank email (optional but impressive)

The blood-bank notification leg (state 8 in the pipeline) sends an email. To make this real:

```bash
aws ses verify-email-identity --email-address your@email.com --region us-east-1
```

Click the verification link in your inbox. SES is now allowed to send from that address.

Add to your `.env`:
```
SES_FROM_EMAIL=your@email.com
SES_REGION=us-east-1
```

---

### 2.5 — Build and deploy

Make sure your `.env` has all the Twilio values from Part 1, then run:

```bash
cd saarathi/
./infra/deploy.sh
```

**What happens step by step:**

```
[1/6] Building Docker image
      → builds the React frontend, embeds it into the Python container
      → takes 2–4 minutes

[2/6] Pushing to ECR
      → creates a private container registry in your AWS account
      → uploads the image (~400 MB, takes 1–3 minutes depending on connection)

[3/6] Creating DynamoDB tables
      → creates 7 tables with on-demand pricing (pay per read/write, not per hour)
      → idempotent: safe to run again if something fails

[4/6] Writing secrets to Parameter Store
      → stores Twilio credentials and API keys securely
      → never in environment variables or code

[5/6] Deploying App Runner service
      → App Runner pulls the container and starts it
      → takes 2–4 minutes — the script waits

[6/6] Setting cost alarm
      → AWS Budgets alarm at 75% of $40 cap ($30)
      → emails you if you're approaching the limit
```

When done, you'll see:

```
╔══════════════════════════════════════════════════════════╗
║  Deploy complete!                                        ║
╟──────────────────────────────────────────────────────────╢
║  App:     https://xxxx.us-east-1.awsapprunner.com       ║
║  API:     https://xxxx.us-east-1.awsapprunner.com/docs  ║
║  Webhook: https://xxxx.us-east-1.awsapprunner.com/...   ║
╚══════════════════════════════════════════════════════════╝
```

---

### 2.6 — Update Twilio to point at AWS

Now that you have a permanent URL (no more ngrok):

1. Twilio Console → **Messaging → Try it out → Send a WhatsApp message** → Sandbox settings.
2. Replace the ngrok URL with:
   ```
   https://xxxx.us-east-1.awsapprunner.com/whatsapp/twilio
   ```
3. Save.

From now on, replies go directly to AWS — no laptop needs to be running.

---

### 2.7 — Verify the deployment

```bash
# Check the service is running:
curl https://xxxx.us-east-1.awsapprunner.com/stats

# Should return JSON with donor counts, tier counts, etc.
# Open the cockpit in a browser:
open https://xxxx.us-east-1.awsapprunner.com
```

The cockpit works identically to local — same three tabs, same simulate button, same cost ledger.

---

### Troubleshooting (AWS)

| Problem | Fix |
|---|---|
| Deploy fails at ECR push with auth error | Run `aws ecr get-login-password --region us-east-1 \| docker login --username AWS --password-stdin <account>.dkr.ecr.us-east-1.amazonaws.com` manually |
| App Runner service stuck in OPERATION_IN_PROGRESS | Wait 5 minutes, then check: `aws apprunner describe-service --service-arn <arn> --query 'Service.Status'` |
| Bedrock `AccessDeniedException` in logs | Model access wasn't saved. Go back to Bedrock → Model access and confirm the models show a green checkmark |
| Cost ledger shows LLM calls being made | `LLM_BACKEND` may have been set to `bedrock` when you only wanted `mock`. This is fine for a real rehearsal but costs a few cents |
| Twilio replies not reaching AWS | App Runner health check must pass first. Check logs: AWS Console → App Runner → your service → Logs |

---

## Part 3 — Jury demo script (live WhatsApp)

Run through this before the presentation so it's smooth.

---

**Setup (5 min before the jury arrives):**
- Make sure ngrok is running (if local) or the AWS URL is up
- Backend running: `./run.sh` (or check the App Runner service is RUNNING)
- Cockpit open in browser, one need in `NEED_RAISED` state ready to go
- Your demo phone has joined the Twilio sandbox

---

**The 5-minute demo:**

**[0:00]** Open the cockpit. Point at the stats strip.
> "This is Saarathi — an autonomous coordinator for blood donation. Each card is one transfusion requirement. The system runs the whole conversation automatically. The volunteer does one thing: approve a message before it goes out."

**[0:40]** Find a `NEED_RAISED` card → **▶ Initiate outreach**.
> "The system just ranked all matching donors using the churn model — the ones most likely to say yes and least likely to burn out come first."

**[0:55]** → **✓ Approve send**.
> "That's the volunteer's only required action. One tap."

**[1:05]** Show the demo phone — WhatsApp message arrives.
> "That's a real WhatsApp message. It went out via Twilio, templated, no LLM used."

**[1:20]** Reply `haan ready hoon` from the phone.
> "The donor replies in Hindi."

**[1:30]** Watch the board update.
> "The cascade classified that as YES at Layer 0 — regex, no network call, $0. Watch the cost ledger."

**[1:40]** Open **Cost Ledger**.
> "Zero LLM calls. The cascade handled it. That's the frugal AI thesis. At national scale this is the difference between a $50,000/year API bill and a $200 one."

**[2:10]** Now reply `stop` from the phone.
> "OPT-OUT. Watch what happens."

**[2:20]** Card fails immediately.
> "STOP is honoured instantly. That donor will never be contacted again. This is the DPDP privacy pillar — and it's also free, because it's Layer 0 regex."

**[2:40]** Click the **ML Model** tab.
> "The churn model that powers donor ranking. Real Logistic Regression, 4,446 labelled donors, AUC 0.9986. Here's the confusion matrix — one missed churn out of 135 actually-inactive donors."

**[3:30]** Back to cockpit → open **Bridges** tab → select a critical bridge.
> "This is the 30-day coverage forecast. Red means fewer than 50% eligible donors. The ranked shortlist shows who the system would ask next, and flags donors who've been asked too many times."

**[4:00]** Close with:
> "15 manual actions per transfusion down to one approval tap. ~$0 per conversation. No PII ever crossed an LLM boundary. That's Saarathi."

---

## Appendix — Environment variables quick reference

| Variable | What it does | Example |
|---|---|---|
| `CHANNEL_BACKEND` | `sim` = no network · `live` = real WhatsApp/email | `live` |
| `STORE_BACKEND` | `local` = SQLite · `dynamo` = DynamoDB | `local` |
| `LLM_BACKEND` | `mock` = $0 · `bedrock` = real AI | `mock` |
| `WA_PROVIDER` | `twilio` = sandbox · `meta` = production | `twilio` |
| `TWILIO_ACCOUNT_SID` | From Twilio console Account Info | `ACxxx...` |
| `TWILIO_AUTH_TOKEN` | From Twilio console Account Info | `xxx...` |
| `TWILIO_WA_FROM` | Twilio sandbox number (fixed) | `whatsapp:+14155238886` |
| `WA_DEMO_PHONE_TO` | Your demo phone — all outbound goes here | `whatsapp:+919XXXXXXXXX` |
| `SES_FROM_EMAIL` | Verified SES sender for blood-bank email | `you@email.com` |

---

## Appendix — File map

```
saarathi/
├── run.sh                  Start backend + frontend locally
├── .env.example            Copy to .env and fill in credentials
├── Dockerfile              Single container: backend + embedded frontend
├── requirements.txt        Python deps (includes twilio)
├── infra/
│   ├── deploy.sh           One-command AWS deploy
│   └── create_tables.py    DynamoDB table creation (run by deploy.sh)
├── api/
│   ├── main.py             FastAPI routes + /whatsapp/twilio webhook
│   └── comms/channel.py    WhatsApp send (Twilio or Meta)
├── frontend/src/App.jsx    React cockpit
├── GUIDE.md                Volunteer operator guide
├── PRODUCT_EXPLAINED.md    Judge / stakeholder explainer
└── DEPLOY_GUIDE.md         This file
```
