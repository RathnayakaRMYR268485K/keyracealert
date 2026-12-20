"""Roll back the serving endpoint to the previously approved model version.

    python scripts/rollback.py plan                 # show current vs. rollback target (read-only)
    python scripts/rollback.py execute --reject-current --via github
    python scripts/rollback.py execute --via local  # runs deploy_approved.sh from your machine

Procedure (see deliverables/Technical_Decision_Note.md):
 1. Read the package ARN currently deployed (serving stack output DeployedModelPackageArn).
 2. Pick the newest *other* package in the group whose status is Approved.
 3. Optionally mark the faulty version Rejected so it can never be redeployed by accident.
 4. Redeploy the target through the same CI/CD path (GitHub workflow_dispatch) or locally.
 5. Verify: smoke test asserts the endpoint now reports the rollback target's ModelVersion.
"""

from __future__ import annotations

import argparse
import os
import subprocess
import sys

import boto3

GROUP = os.getenv("MODEL_PACKAGE_GROUP", "election-desk-race-classifier")
STACK = os.getenv("SERVING_STACK", "election-desk-serving")


def current_package(cfn) -> str:
    outs = cfn.describe_stacks(StackName=STACK)["Stacks"][0]["Outputs"]
    return next(o["OutputValue"] for o in outs if o["OutputKey"] == "DeployedModelPackageArn")


def rollback_target(sm, current: str) -> dict | None:
    pkgs = sm.list_model_packages(ModelPackageGroupName=GROUP, ModelApprovalStatus="Approved",
                                  SortBy="CreationTime", SortOrder="Descending")["ModelPackageSummaryList"]
    current_version = int(current.rsplit("/", 1)[1])
    older = [p for p in pkgs if p["ModelPackageVersion"] < current_version]
    if not older:
        return None
    return sm.describe_model_package(ModelPackageName=older[0]["ModelPackageArn"])


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("action", choices=["plan", "execute"])
    p.add_argument("--reject-current", action="store_true")
    p.add_argument("--via", choices=["github", "local"], default="github")
    a = p.parse_args()
    sm, cfn = boto3.client("sagemaker"), boto3.client("cloudformation")

    current = current_package(cfn)
    target = rollback_target(sm, current)
    print(f"Currently deployed : {current}")
    if not target:
        print("No earlier Approved version exists - nothing to roll back to.")
        return 1
    version = target.get("CustomerMetadataProperties", {}).get("ModelVersion")
    print(f"Rollback target    : {target['ModelPackageArn']} (release {version})")
    if a.action == "plan":
        return 0

    if a.reject_current:
        sm.update_model_package(ModelPackageArn=current, ModelApprovalStatus="Rejected",
                                ApprovalDescription="Rejected during rollback")
        print(f"Marked {current} as Rejected")
    if a.via == "github":
        cmd = ["gh", "workflow", "run", "deploy_model.yml", "--ref", "main",
               "-f", f"model_package_arn={target['ModelPackageArn']}"]
    else:
        cmd = ["bash", "scripts/deploy_approved.sh", target["ModelPackageArn"]]
    print("Running:", " ".join(cmd))
    return subprocess.call(cmd)


if __name__ == "__main__":
    sys.exit(main())
