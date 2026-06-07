# Saarathi — Deploy & Live WhatsApp Guide

## Overview

Two tracks, do them in this order:

1. **WhatsApp sandbox via Twilio** — 10 minutes, no business verification, works on any phone. Do this first; you can test everything locally before touching AWS.
2. **AWS deploy** — containerised App Runner, one command, ~$0.52 for the demo day.

---

## Track 1 — Twilio WhatsApp sandbox (local, 10 min)

Twilio gives you a real sandbox WhatsApp number instantly. You send a join code once from your phone and any message you send back routes through Saarathi's cascade. No Meta business account, no approval.

### Step 1 — Create a Twilio account

1. Go to [twilio.com](https://twilio.com) → **Sign up free**.
2. Dashboard → **Account Info** (top left). Copy:
   - `Account SID` → `TWILIO_ACCOUNT_SID`
   - `Auth Token` → `TWILIO_AUTH_TOKEN`

### Step 2 — Enable the WhatsApp sandbox

1. In Twilio Console: **Messaging → Try it out → Send a WhatsApp message**.
2. You'll see the sandbox number: **+1 415 523 8886** (always the same for all Twilio sandboxes).
3. You'll see a join code, e.g. `join silver-tiger`.
4. **From your phone** (and each jury member's phone), send that join code to `+14155238886` on WhatsApp. You'll get a confirmation. That's it — your number is now a sandbox recipient.

### Step 3 — Configure `.env`

```bash
cp .env.example .env
```

Edit `.env` — fill in only these lines for the local WhatsApp test:

```
CHANNEL_BACKEND=live
STORE_BACKEND=local
LLM_BACKEND=mock

WA_PROVIDER=twilio
TWILIO_ACCOUNT_SID=ACxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_AUTH_TOKEN=xxxxxxxxxxxxxxxxxxxxxxxxxxxxxxxx
TWILIO_WA_FROM=whatsapp:+14155238886
WA_DEMO_PHONE_TO=whatsapp:+91XXXXXXXXXX     # ← YOUR phone number
```

`WA_DEMO_PHONE_TO` is the key for the demo: since the CSV has no real donor phones, every outbound message is redirected to this one number, so you or a jury member actually receive it on WhatsApp.

### Step 4 — Expose local backend with ngrok

Twilio needs a public HTTPS URL to deliver reply webhooks.

```bash
# Install: brew install ngrok  (then sign up at ngrok.com and run: ngrok config add-authtoken <token>)
ngrok http 8000
# Copy the https://xxxx.ngrok-free.app URL
```

ngrok free tier: URL changes on restart. For the demo day, keep the terminal open. Paid ngrok ($8/month) gives a stable URL.

### Step 5 — Register the Twilio webhook

In Twilio Console → **Messaging → Try it out → Send a WhatsApp message** → scroll to **Sandbox settings**:

- **When a message comes in**: `https://xxxx.ngrok-free.app/whatsapp/twilio`
- Method: `HTTP POST`
- Click **Save**.

### Step 6 — Run and demo

```bash
./run.sh
```

**The live WhatsApp flow:**

1. Open the cockpit at `http://localhost:5173`.
2. Find a need in `NEED_RAISED` → **▶ Initiate outreach** → **✓ Approve send**.
3. Your phone receives a real WhatsApp message: *"Hi! A patient in your blood bridge needs support…"*
4. Reply `haan ready hoon` from your phone.
5. Twilio hits `/whatsapp/twilio` → cascade classifies it at Layer 0 (regex, $0) → need advances on the board.
6. Open **Cost Ledger**: `0 LLM calls · 99.9% no-LLM`. That's the frugal AI thesis live.
7. Reply `stop` → instant opt-out, card fails → **"STOP is honoured immediately. No PII ever left the box."**

---

## Track 2 — AWS deploy

### Prerequisites

```bash
brew install awscli jq
aws configure        # Access Key, Secret, region us-east-1
# Verify:
aws sts get-caller-identity
```

Docker must be running (`docker info`).

### Enable Bedrock models first

AWS Console → **Amazon Bedrock → Model access → Manage model access**. Enable:
- `Amazon Nova Micro` (reply classification, cheapest)
- `Anthropic Claude Haiku 4.5` (multilingual nudge, stretch)

Takes 0–5 minutes, usually instant.

### One-command deploy

Make sure your `.env` has all the Twilio vars filled in, then:

```bash
./infra/deploy.sh
```

The script does:
1. Builds Docker image (frontend + backend in one container)
2. Pushes to ECR (creates the repo if needed)
3. Creates DynamoDB tables (on-demand pricing, idempotent)
4. Stores secrets in Parameter Store
5. Creates App Runner service (1 vCPU / 2 GB)
6. Sets $40 budget alarm (alerts at 75% = $30)

Output at the end:
```
App:          https://xxxx.us-east-1.awsapprunner.com
Twilio hook:  https://xxxx.us-east-1.awsapprunner.com/whatsapp/twilio
```

### Update Twilio webhook to the AWS URL

In Twilio Console → Sandbox settings:
- **When a message comes in**: `https://xxxx.us-east-1.awsapprunner.com/whatsapp/twilio`

### Verify SES for blood-bank email

```bash
aws ses verify-email-identity --email-address you@yourdomain.com --region us-east-1
```

Click the verification link. SES sandbox mode can only send to verified addresses — fine for the demo.

---

## Environment reference

| Goal | `.env` settings |
|---|---|
| Local dev, zero cost, zero network | `STORE_BACKEND=local` · `LLM_BACKEND=mock` · `CHANNEL_BACKEND=sim` |
| **Local + real WhatsApp demo** | `STORE_BACKEND=local` · `LLM_BACKEND=mock` · `CHANNEL_BACKEND=live` · `WA_PROVIDER=twilio` |
| Local + real Bedrock (rehearsal) | `STORE_BACKEND=local` · `LLM_BACKEND=bedrock` · `CHANNEL_BACKEND=sim` |
| Full AWS production | `STORE_BACKEND=dynamo` · `LLM_BACKEND=bedrock` · `CHANNEL_BACKEND=live` |

---

## Cost estimate (AWS, demo day)

| Service | Est. cost |
|---|---|
| App Runner (1 vCPU / 2 GB, 8 h) | ~$0.51 |
| DynamoDB on-demand (<1 000 ops) | ~$0.00 |
| Bedrock Nova Micro (~50 calls) | ~$0.0003 |
| ECR (1 image push) | ~$0.01 |
| **Total** | **~$0.52** |

---

## Troubleshooting

**Twilio webhook: my reply doesn't advance the card.**
Check: (a) ngrok is still running, (b) `WA_DEMO_PHONE_TO` in `.env` matches your phone exactly (include `whatsapp:` prefix, e.g. `whatsapp:+919XXXXXXXXX`). Twilio sends `From` as `whatsapp:+919XXXXXXXXX` — the webhook strips the prefix before comparing.

**Card stays in DONOR_ASKED after I reply.**
Make sure there IS a need in `DONOR_ASKED` state on the board. If you replied before clicking Approve, the need is still in `AWAITING_APPROVAL`. The webhook only routes to `DONOR_ASKED` needs.

**App Runner deploy times out.**
App Runner cold starts take 2–3 min on first deploy. Re-run `describe-service` after 5 min:
```bash
aws apprunner describe-service --service-arn <arn> --query 'Service.Status'
```

**Bedrock AccessDeniedException.**
Enable model access in the AWS Console (see above). This is the most common deploy issue.
