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
SERVICE_NAME="saarathi-app"

echo "=== Saarathi deploy → ${REGION} / account ${ACCOUNT} ==="

# 1. Build frontend + Docker image
# NOTE: App Runner runs linux/amd64 only. On Apple Silicon a plain `docker build`
# produces an arm64 image that App Runner can pull but not execute, so we force the
# platform and disable provenance to push a clean single-arch manifest.
echo "[1/6] Building Docker image (linux/amd64)…"
cd "$(dirname "$0")/.."
docker buildx build --platform linux/amd64 --provenance=false \
  -t "${REPO}:${IMAGE_TAG}" --load .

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
if [ -f ".venv/bin/python" ]; then
  .venv/bin/python -m infra.create_tables
elif command -v python3 >/dev/null 2>&1; then
  python3 -m infra.create_tables
else
  python -m infra.create_tables
fi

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

# Create ECR access role for App Runner if it does not exist
ROLE_NAME="SaarathiAppRunnerECRAccessRole"
ROLE_ARN=$(aws iam get-role --role-name "${ROLE_NAME}" --query "Role.Arn" --output text 2>/dev/null || true)
if [ -z "${ROLE_ARN}" ]; then
  echo "  Creating IAM role ${ROLE_NAME} for ECR access..."
  cat <<EOF > /tmp/apprunner-trust-policy.json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "build.apprunner.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
EOF
  ROLE_ARN=$(aws iam create-role --role-name "${ROLE_NAME}" \
    --assume-role-policy-document file:///tmp/apprunner-trust-policy.json \
    --query "Role.Arn" --output text)
  aws iam attach-role-policy --role-name "${ROLE_NAME}" \
    --policy-arn "arn:aws:iam::aws:policy/service-role/AWSAppRunnerServicePolicyForECRAccess"
  echo "  Waiting 10s for IAM role propagation..."
  sleep 10
fi

# Create runtime instance role for App Runner if it does not exist
INSTANCE_ROLE_NAME="SaarathiAppRunnerInstanceRole"
INSTANCE_ROLE_ARN=$(aws iam get-role --role-name "${INSTANCE_ROLE_NAME}" --query "Role.Arn" --output text 2>/dev/null || true)
if [ -z "${INSTANCE_ROLE_ARN}" ]; then
  echo "  Creating IAM role ${INSTANCE_ROLE_NAME} for runtime permissions..."
  cat <<EOF > /tmp/apprunner-instance-trust-policy.json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Effect": "Allow",
      "Principal": {
        "Service": "tasks.apprunner.amazonaws.com"
      },
      "Action": "sts:AssumeRole"
    }
  ]
}
EOF
  INSTANCE_ROLE_ARN=$(aws iam create-role --role-name "${INSTANCE_ROLE_NAME}" \
    --assume-role-policy-document file:///tmp/apprunner-instance-trust-policy.json \
    --query "Role.Arn" --output text)
  aws iam attach-role-policy --role-name "${INSTANCE_ROLE_NAME}" \
    --policy-arn "arn:aws:iam::aws:policy/AmazonDynamoDBFullAccess"
  aws iam attach-role-policy --role-name "${INSTANCE_ROLE_NAME}" \
    --policy-arn "arn:aws:iam::aws:policy/AmazonBedrockFullAccess"
  echo "  Waiting 10s for instance IAM role propagation..."
  sleep 10
fi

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

# Convert ENV_VARS to JSON using jq safely
ENV_JSON=$(jq -n --arg vars "${ENV_VARS}" '$vars | split(",") | map(split("=")) | map({(.[0]): (.[1:] | join("="))}) | add')

# Build the source configuration JSON
SOURCE_CONFIG=$(jq -n \
  --arg img "${ECR_URI}:${IMAGE_TAG}" \
  --arg role "${ROLE_ARN}" \
  --argjson env "${ENV_JSON}" \
  '{
    ImageRepository: {
      ImageIdentifier: $img,
      ImageConfiguration: {
        Port: "8000",
        RuntimeEnvironmentVariables: $env
      },
      ImageRepositoryType: "ECR"
    },
    AutoDeploymentsEnabled: false,
    AuthenticationConfiguration: {
      AccessRoleArn: $role
    }
  }')

SERVICE_ARN=$(aws apprunner list-services --region "${REGION}" \
  --query "ServiceSummaryList[?ServiceName=='${SERVICE_NAME}'].ServiceArn" \
  --output text 2>/dev/null || true)

_wait_running() {
  local arn="$1"
  echo "  Polling until service is RUNNING…"
  for i in $(seq 1 60); do
    S=$(aws apprunner describe-service --service-arn "${arn}" --region "${REGION}" \
          --query 'Service.Status' --output text 2>/dev/null)
    echo "    $(date +%H:%M:%S) → ${S}"
    [ "${S}" = "RUNNING" ] && return 0
    [ "${S}" = "CREATE_FAILED" ] || [ "${S}" = "OPERATION_FAILED" ] && return 1
    sleep 15
  done
  echo "  (timed out waiting for RUNNING)" && return 1
}

if [ -z "${SERVICE_ARN}" ]; then
  echo "  Creating new App Runner service…"
  aws apprunner create-service \
    --service-name "${SERVICE_NAME}" \
    --region "${REGION}" \
    --source-configuration "${SOURCE_CONFIG}" \
    --instance-configuration "{\"Cpu\":\"1 vCPU\",\"Memory\":\"2 GB\",\"InstanceRoleArn\":\"${INSTANCE_ROLE_ARN}\"}" > /tmp/apprunner_create.json
  SERVICE_ARN=$(jq -r '.Service.ServiceArn' /tmp/apprunner_create.json)
  _wait_running "${SERVICE_ARN}"
else
  echo "  Triggering new deployment on existing service ${SERVICE_ARN}…"
  # update-service with the same :latest tag is a no-op in App Runner — it won't
  # re-pull the new image. Use start-deployment to force a fresh ECR pull.
  aws apprunner start-deployment --service-arn "${SERVICE_ARN}" --region "${REGION}" > /dev/null
  _wait_running "${SERVICE_ARN}"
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
