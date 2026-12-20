"""Review and approve / reject model package versions in the SageMaker Model Registry.

    python scripts/approve_model.py list
    python scripts/approve_model.py approve <model-package-arn> --note "Reviewed eval v1"
    python scripts/approve_model.py reject  <model-package-arn> --note "Rolled back"

Approving a version emits a "SageMaker Model Package State Change" event; the EventBridge
rule in infra/approval_trigger.yaml forwards it to GitHub, which starts
.github/workflows/deploy_model.yml. You can also approve in SageMaker Studio.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
from urllib.parse import urlparse

import boto3

GROUP = os.getenv("MODEL_PACKAGE_GROUP", "election-desk-race-classifier")


def read_metrics(s3, pkg: dict) -> dict:
    try:
        uri = pkg["ModelMetrics"]["ModelQuality"]["Statistics"]["S3Uri"]
        u = urlparse(uri)
        body = s3.get_object(Bucket=u.netloc, Key=u.path.lstrip("/"))["Body"].read()
        return json.loads(body)["multiclass_classification_metrics"]
    except Exception as exc:  # metrics are informative only
        return {"error": str(exc)}


def list_versions(sm, s3) -> None:
    pkgs = sm.list_model_packages(ModelPackageGroupName=GROUP, SortBy="CreationTime",
                                  SortOrder="Descending", MaxResults=20)["ModelPackageSummaryList"]
    for summary in pkgs:
        pkg = sm.describe_model_package(ModelPackageName=summary["ModelPackageArn"])
        m = read_metrics(s3, pkg)
        version = pkg.get("CustomerMetadataProperties", {}).get("ModelVersion", "?")
        f1 = m.get("macro_f1", {}).get("value", "?")
        rec = m.get("swing_recall", {}).get("value", "?")
        print(f"v{pkg['ModelPackageVersion']:<3} {pkg['ModelApprovalStatus']:<22} release={version:<12} "
              f"macroF1={f1} swingRecall={rec}\n     {pkg['ModelPackageArn']}")


def set_status(sm, arn: str, status: str, note: str) -> None:
    sm.update_model_package(ModelPackageArn=arn, ModelApprovalStatus=status, ApprovalDescription=note)
    print(f"{arn} -> {status}")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("action", choices=["list", "approve", "reject"])
    p.add_argument("arn", nargs="?")
    p.add_argument("--note", default="Reviewed evaluation report against release criteria")
    a = p.parse_args()
    sm, s3 = boto3.client("sagemaker"), boto3.client("s3")
    if a.action == "list":
        list_versions(sm, s3)
    elif not a.arn:
        sys.exit("Model package ARN required")
    else:
        set_status(sm, a.arn, "Approved" if a.action == "approve" else "Rejected", a.note)


if __name__ == "__main__":
    main()
