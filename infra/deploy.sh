#!/usr/bin/env bash
# Saarathi — one-shot AWS deploy script
# Usage: ./infra/deploy.sh
# Requires: AWS CLI configured, Docker running, jq installed.
set -euo pipefail

REGION="${AWS_REGION:-us-east-1}"
ACCOUNT=$(aws sts get-caller-identity --query Account --output text)
REPO="saarathi-api"
IMAGE_TAG="latest"
ECR_URI="${ACCOUNT}.dkr.ecr.${REGION}.amazonaws.com/${REPO}"
SERVICE_NAME="saarathi"

echo "=== Saarathi deploy → ${REGION} / account ${ACCOUNT} ==="

# 1. Build frontend + Docker image
echo "[1/6] Building Docker image…"
cd "$(dirname "$0")/.."
docker build -t "${REPO}:${IMAGE_TAG}" .

# 2. Push to ECR
echo "[2/6] Pushing to ECR…"
aws ecr describe-repositories --repository-names "${REPO}" --region "${REGION}" > /dev/null 2>&1 || \
  aws ecr create-repository --repository-name "${REPO}" --region "${REGION}" > /dev/null
aws ecr get-login-password --region "${REGION}" | \
  docker login --username AWS --password-stdin "${ACCOUNT}.dkr.ecr.${REGION}.amazonaws.com"
docker tag  "${REPO}:${IMAGE_TAG}" "${ECR_URI}:${IMAGE_TAG}"
docker push "${ECR_URI}:${IMAGE_TAG}"
echo "  ✓ pushed ${ECR_URI}:${IMAGE_TAG}"

# 3. Create DynamoDB tables (idempotent)
echo "[3/6] Creating DynamoDB tables…"
python -m infra.create_tables

# 4. Store secrets in Parameter Store
echo "[4/6] Writing secrets to Parameter Store…"
_param() {
  local name="$1" val="$2" type="${3:-String}"
  aws ssm put-parameter --name "/saarathi/${name}" --value "${val}" \
      --type "${type}" --overwrite --region "${REGION}" > /dev/null
  echo "  ✓ /saarathi/${name}"
}

# Read from .env if present, otherwise use env vars
if [ -f .env ]; then source .env; fi

[ -n "${WA_PHONE_NUMBER_ID:-}" ] && _param "WA_PHONE_NUMBER_ID"    "${WA_PHONE_NUMBER_ID}"    SecureString
[ -n "${WA_ACCESS_TOKEN:-}" ]    && _param "WA_ACCESS_TOKEN"        "${WA_ACCESS_TOKEN}"        SecureString
[ -n "${WA_VERIFY_TOKEN:-}" ]    && _param "WA_VERIFY_TOKEN"        "${WA_VERIFY_TOKEN}"        SecureString
[ -n "${WA_DEMO_PHONE_OVERRIDE:-}" ] && _param "WA_DEMO_PHONE_OVERRIDE" "${WA_DEMO_PHONE_OVERRIDE}" String
[ -n "${SES_FROM_EMAIL:-}" ]     && _param "SES_FROM_EMAIL"         "${SES_FROM_EMAIL}"         String

# 5. Create/update App Runner service
echo "[5/6] Deploying App Runner service…"
ENV_VARS="STORE_BACKEND=dynamo,LLM_BACKEND=bedrock,CHANNEL_BACKEND=live"
ENV_VARS="${ENV_VARS},AWS_REGION=${REGION}"
ENV_VARS="${ENV_VARS},CLASSIFY_MODEL_ID=${CLASSIFY_MODEL_ID:-us.amazon.nova-micro-v1:0}"
ENV_VARS="${ENV_VARS},GEN_MODEL_ID=${GEN_MODEL_ID:-us.anthropic.claude-haiku-4-5-20251001-v1:0}"
ENV_VARS="${ENV_VARS},BEDROCK_REGION=${BEDROCK_REGION:-us-east-1}"
ENV_VARS="${ENV_VARS},WA_PHONE_NUMBER_ID=${WA_PHONE_NUMBER_ID:-}"
ENV_VARS="${ENV_VARS},WA_ACCESS_TOKEN=${WA_ACCESS_TOKEN:-}"
ENV_VARS="${ENV_VARS},WA_VERIFY_TOKEN=${WA_VERIFY_TOKEN:-saarathi-verify}"
ENV_VARS="${ENV_VARS},WA_DEMO_PHONE_OVERRIDE=${WA_DEMO_PHONE_OVERRIDE:-}"
ENV_VARS="${ENV_VARS},SES_FROM_EMAIL=${SES_FROM_EMAIL:-}"
ENV_VARS="${ENV_VARS},SES_REGION=${REGION}"
ENV_VARS="${ENV_VARS},LLM_DAILY_CALL_CAP=200,BUDGET_ALERT_USD=30"

SERVICE_ARN=$(aws apprunner list-services --region "${REGION}" \
  --query "ServiceSummaryList[?ServiceName=='${SERVICE_NAME}'].ServiceArn" \
  --output text 2>/dev/null || true)

if [ -z "${SERVICE_ARN}" ]; then
  echo "  Creating new App Runner service…"
  aws apprunner create-service \
    --service-name "${SERVICE_NAME}" \
    --region "${REGION}" \
    --source-configuration "{
      \"ImageRepository\": {
        \"ImageIdentifier\": \"${ECR_URI}:${IMAGE_TAG}\",
        \"ImageConfiguration\": {
          \"Port\": \"8000\",
          \"RuntimeEnvironmentVariables\": {
            $(echo "${ENV_VARS}" | tr ',' '\n' | sed 's/=/" : "/;s/^/"/;s/$/"/' | paste -sd ',')
          }
        },
        \"ImageRepositoryType\": \"ECR\"
      },
      \"AutoDeploymentsEnabled\": false
    }" \
    --instance-configuration '{"Cpu":"1 vCPU","Memory":"2 GB"}' > /tmp/apprunner_create.json
  SERVICE_ARN=$(jq -r '.Service.ServiceArn' /tmp/apprunner_create.json)
  echo "  Waiting for service to start (2-3 min)…"
  aws apprunner wait service-running --service-arn "${SERVICE_ARN}" --region "${REGION}" 2>/dev/null || true
else
  echo "  Updating existing service ${SERVICE_ARN}…"
  aws apprunner update-service \
    --service-arn "${SERVICE_ARN}" \
    --region "${REGION}" \
    --source-configuration "{
      \"ImageRepository\": {
        \"ImageIdentifier\": \"${ECR_URI}:${IMAGE_TAG}\",
        \"ImageConfiguration\": {\"Port\": \"8000\"},
        \"ImageRepositoryType\": \"ECR\"
      }
    }" > /dev/null
fi

SERVICE_URL=$(aws apprunner describe-service --service-arn "${SERVICE_ARN}" --region "${REGION}" \
  --query 'Service.ServiceUrl' --output text)

# 6. Budget alarm
echo "[6/6] Setting cost alarm…"
aws budgets create-budget --account-id "${ACCOUNT}" \
  --budget "{
    \"BudgetName\": \"saarathi-hackathon\",
    \"BudgetLimit\": {\"Amount\": \"40\", \"Unit\": \"USD\"},
    \"TimeUnit\": \"MONTHLY\",
    \"BudgetType\": \"COST\"
  }" \
  --notifications-with-subscribers "[{
    \"Notification\": {
      \"NotificationType\": \"ACTUAL\",
      \"ComparisonOperator\": \"GREATER_THAN\",
      \"Threshold\": 75
    },
    \"Subscribers\": [{\"SubscriptionType\": \"EMAIL\", \"Address\": \"${SES_FROM_EMAIL:-admin@example.com}\"}]
  }]" 2>/dev/null || echo "  (budget alarm already exists)"

echo ""
echo "╔══════════════════════════════════════════════════════════╗"
echo "║  Deploy complete!                                        ║"
echo "╟──────────────────────────────────────────────────────────╢"
echo "║  App:     https://${SERVICE_URL}"
echo "║  API:     https://${SERVICE_URL}/docs"
echo "║  Webhook: https://${SERVICE_URL}/whatsapp/webhook"
echo "╚══════════════════════════════════════════════════════════╝"
echo ""
echo "Next: register https://${SERVICE_URL}/whatsapp/webhook in Meta Developer Console."
