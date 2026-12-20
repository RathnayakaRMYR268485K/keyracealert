#!/usr/bin/env bash
# Delete every billable resource once evidence is captured.
set -uo pipefail
REGION="${AWS_REGION:-us-east-1}"
del() { echo "Deleting $1"; aws cloudformation delete-stack --region "$REGION" --stack-name "$1";
        aws cloudformation wait stack-delete-complete --region "$REGION" --stack-name "$1"; }

del election-desk-serving            # endpoint, API Gateway, Lambda
del election-desk-approval-trigger
del election-desk-guardrail
aws sagemaker delete-pipeline --region "$REGION" --pipeline-name election-desk-race-classifier || true
for arn in $(aws sagemaker list-model-packages --region "$REGION" --model-package-group-name election-desk-race-classifier \
             --query 'ModelPackageSummaryList[].ModelPackageArn' --output text); do
  aws sagemaker delete-model-package --region "$REGION" --model-package-name "$arn"
done
BUCKET=$(aws cloudformation describe-stacks --region "$REGION" --stack-name election-desk-bootstrap \
  --query "Stacks[0].Outputs[?OutputKey=='ArtifactBucket'].OutputValue" --output text 2>/dev/null)
if [[ -n "${BUCKET:-}" && "$BUCKET" != "None" ]]; then
  python - "$BUCKET" <<'PY'
import sys, boto3
boto3.resource("s3").Bucket(sys.argv[1]).object_versions.delete()
PY
fi
del election-desk-github-oidc
del election-desk-bootstrap
echo "Teardown complete. Check Billing > Cost Explorer the next day to confirm."
