#!/usr/bin/env bash
# Deploy an APPROVED SageMaker model package to the serverless serving stack and verify it.
# Called by .github/workflows/deploy_model.yml (and usable locally for the rollback drill).
#
#   bash scripts/deploy_approved.sh <model-package-arn>
#
# Required env: CFN_EXECUTION_ROLE_ARN, SERVING_MODEL_ROLE_ARN
# Optional env: SERVING_STACK (default election-desk-serving)
set -euo pipefail

ARN="${1:?usage: deploy_approved.sh <model-package-arn>}"
STACK="${SERVING_STACK:-election-desk-serving}"
: "${CFN_EXECUTION_ROLE_ARN:?set CFN_EXECUTION_ROLE_ARN}"
: "${SERVING_MODEL_ROLE_ARN:?set SERVING_MODEL_ROLE_ARN}"

echo "::group::1. Verify Model Registry approval"
STATUS=$(aws sagemaker describe-model-package --model-package-name "$ARN" --query ModelApprovalStatus --output text)
VERSION=$(aws sagemaker describe-model-package --model-package-name "$ARN" \
  --query 'CustomerMetadataProperties.ModelVersion' --output text)
echo "package=$ARN status=$STATUS release=$VERSION"
if [[ "$STATUS" != "Approved" ]]; then
  echo "::error::Refusing to deploy: package status is $STATUS (must be Approved)"
  exit 1
fi
echo "::endgroup::"

echo "::group::2. Deploy serving stack (CloudFormation)"
# A first deploy that failed leaves the stack in ROLLBACK_COMPLETE (no resources, cannot be
# updated). Remove it so this deploy can create it again.
PREV=$(aws cloudformation describe-stacks --stack-name "$STACK" --query 'Stacks[0].StackStatus' \
  --output text 2>/dev/null || echo NONE)
if [[ "$PREV" == "ROLLBACK_COMPLETE" ]]; then
  echo "Stack $STACK is ROLLBACK_COMPLETE from an earlier failed create; deleting it first"
  aws cloudformation delete-stack --stack-name "$STACK"
  aws cloudformation wait stack-delete-complete --stack-name "$STACK"
fi
aws cloudformation deploy \
  --stack-name "$STACK" \
  --template-file infra/serving.yaml \
  --role-arn "$CFN_EXECUTION_ROLE_ARN" \
  --capabilities CAPABILITY_IAM \
  --no-fail-on-empty-changeset \
  --parameter-overrides \
    ModelPackageArn="$ARN" \
    ModelVersion="$VERSION" \
    ModelExecutionRoleArn="$SERVING_MODEL_ROLE_ARN"
echo "::endgroup::"

echo "::group::3. Wait for endpoint InService"
ENDPOINT=$(aws cloudformation describe-stacks --stack-name "$STACK" \
  --query "Stacks[0].Outputs[?OutputKey=='EndpointName'].OutputValue" --output text)
aws sagemaker wait endpoint-in-service --endpoint-name "$ENDPOINT"
aws sagemaker describe-endpoint --endpoint-name "$ENDPOINT" \
  --query '{name:EndpointName,status:EndpointStatus,config:EndpointConfigName}' --output table
echo "::endgroup::"

echo "::group::4. Authenticated smoke test + deployed version check"
python scripts/smoke_test_endpoint.py --stack "$STACK" --expect-version "$VERSION" --expect-package "$ARN"
echo "::endgroup::"
