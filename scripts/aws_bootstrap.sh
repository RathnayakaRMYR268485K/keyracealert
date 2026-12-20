#!/usr/bin/env bash
# One-time AWS setup for the election desk. Uses your local AWS credentials (never committed).
#   GITHUB_REPOSITORY=owner/repo bash scripts/aws_bootstrap.sh
set -euo pipefail
REGION="${AWS_REGION:-us-east-1}"
REPO="${GITHUB_REPOSITORY:?set GITHUB_REPOSITORY=owner/repo}"
CREATE_OIDC="${CREATE_OIDC_PROVIDER:-true}"

aws cloudformation deploy --region "$REGION" --stack-name election-desk-bootstrap \
  --template-file infra/bootstrap.yaml --capabilities CAPABILITY_IAM
BUCKET=$(aws cloudformation describe-stacks --region "$REGION" --stack-name election-desk-bootstrap \
  --query "Stacks[0].Outputs[?OutputKey=='ArtifactBucket'].OutputValue" --output text)

aws cloudformation deploy --region "$REGION" --stack-name election-desk-github-oidc \
  --template-file infra/github_oidc.yaml --capabilities CAPABILITY_IAM \
  --parameter-overrides GitHubRepository="$REPO" ArtifactBucket="$BUCKET" CreateOidcProvider="$CREATE_OIDC"

aws cloudformation deploy --region "$REGION" --stack-name election-desk-guardrail \
  --template-file infra/bedrock_guardrail.yaml

if aws secretsmanager describe-secret --region "$REGION" --secret-id election-desk/github-dispatch-token >/dev/null 2>&1; then
  aws cloudformation deploy --region "$REGION" --stack-name election-desk-approval-trigger \
    --template-file infra/approval_trigger.yaml --capabilities CAPABILITY_IAM \
    --parameter-overrides GitHubRepository="$REPO"
else
  echo "Skipping approval trigger: create secret election-desk/github-dispatch-token first (see README)."
fi

echo; echo "== Set these GitHub repository variables (Settings > Secrets and variables > Actions > Variables) =="
for s in election-desk-github-oidc; do
  aws cloudformation describe-stacks --region "$REGION" --stack-name "$s" \
    --query 'Stacks[0].Outputs[].[OutputKey,OutputValue]' --output text
done
echo "AWS_REGION $REGION"
echo; echo "== Put these in your local .env for the Bedrock guardrail =="
aws cloudformation describe-stacks --region "$REGION" --stack-name election-desk-guardrail \
  --query 'Stacks[0].Outputs[].[OutputKey,OutputValue]' --output text
