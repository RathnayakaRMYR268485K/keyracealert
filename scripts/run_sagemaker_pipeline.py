"""Upload code + data to S3, upsert the SageMaker Pipeline and start an execution.

    python scripts/run_sagemaker_pipeline.py --model-version v1 --wait
    python scripts/run_sagemaker_pipeline.py --model-version v2-bad --simulate-bad-model --wait

Reads bucket / role / model package group from the outputs of the bootstrap stack
(infra/bootstrap.yaml). Credentials come from your normal AWS profile or SSO session.
"""

from __future__ import annotations

import argparse
import io
import json
import os
import sys
import tarfile
import time
from pathlib import Path

import boto3

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ml_pipeline.pipeline_definition import PIPELINE_NAME, SKLEARN_FRAMEWORK_VERSION, build_definition  # noqa: E402

CODE_DIR = ROOT / "ml_pipeline" / "code"
CODE_FILES = ["train.py", "train_processing.py", "evaluate.py", "inference.py", "common.py"]


def stack_outputs(cfn, stack: str) -> dict:
    desc = cfn.describe_stacks(StackName=stack)["Stacks"][0]
    return {o["OutputKey"]: o["OutputValue"] for o in desc.get("Outputs", [])}


def sklearn_image(region: str) -> str:
    try:
        from sagemaker import image_uris
        return image_uris.retrieve("sklearn", region, version=SKLEARN_FRAMEWORK_VERSION, instance_type="ml.m5.large")
    except ImportError:
        sys.exit("Install the pipeline extras first: pip install -r requirements-pipeline.txt")


def upload_release(s3, bucket: str, prefix: str) -> None:
    for name in CODE_FILES:
        s3.upload_file(str(CODE_DIR / name), bucket, f"{prefix}/code/{name}")
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz") as tar:
        for name in CODE_FILES:
            tar.add(CODE_DIR / name, arcname=name)
    s3.put_object(Bucket=bucket, Key=f"{prefix}/sourcedir.tar.gz", Body=buf.getvalue())
    s3.upload_file(str(ROOT / "data/training/train.csv"), bucket, f"{prefix}/data/train/train.csv")
    s3.upload_file(str(ROOT / "data/training/test.csv"), bucket, f"{prefix}/data/test/test.csv")


def upsert_pipeline(sm, definition: dict, role_arn: str) -> None:
    body = json.dumps(definition)
    existing = sm.list_pipelines(PipelineNamePrefix=PIPELINE_NAME)["PipelineSummaries"]
    if any(p["PipelineName"] == PIPELINE_NAME for p in existing):
        sm.update_pipeline(PipelineName=PIPELINE_NAME, PipelineDefinition=body, RoleArn=role_arn)
        print(f"Updated pipeline {PIPELINE_NAME}")
    else:
        sm.create_pipeline(PipelineName=PIPELINE_NAME, PipelineDefinition=body, RoleArn=role_arn,
                           PipelineDescription="Election desk race classifier: train, evaluate, gate, register")
        print(f"Created pipeline {PIPELINE_NAME}")


def wait(sm, arn: str) -> str:
    seen: dict[str, str] = {}
    while True:
        status = sm.describe_pipeline_execution(PipelineExecutionArn=arn)["PipelineExecutionStatus"]
        for step in sm.list_pipeline_execution_steps(PipelineExecutionArn=arn)["PipelineExecutionSteps"]:
            key, st = step["StepName"], step["StepStatus"]
            if seen.get(key) != st:
                seen[key] = st
                reason = f" - {step['FailureReason']}" if step.get("FailureReason") else ""
                print(f"  {key:<22} {st}{reason}")
        if status in {"Succeeded", "Failed", "Stopped"}:
            return status
        time.sleep(20)


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model-version", required=True, help="Release label, e.g. v1")
    p.add_argument("--simulate-bad-model", action="store_true")
    p.add_argument("--bootstrap-stack", default=os.getenv("BOOTSTRAP_STACK", "election-desk-bootstrap"))
    p.add_argument("--wait", action="store_true")
    p.add_argument("--training-instance-type", default=os.getenv("TRAINING_INSTANCE_TYPE", "ml.m5.large"),
                   help="instance for a Training-job TrainModel step")
    p.add_argument("--train-on", choices=["training", "processing"], default=os.getenv("TRAIN_ON", "training"),
                   help="processing = run train.py in an ml.t3.medium Processing job (for new accounts whose "
                        "training-instance quotas are 0)")
    a = p.parse_args()

    session = boto3.Session()
    region = session.region_name or sys.exit("Set AWS_REGION / AWS_DEFAULT_REGION")
    outputs = stack_outputs(session.client("cloudformation"), a.bootstrap_stack)
    bucket, role_arn, group = outputs["ArtifactBucket"], outputs["SageMakerExecutionRoleArn"], outputs["ModelPackageGroupName"]

    prefix = f"releases/{a.model_version}"
    upload_release(session.client("s3"), bucket, prefix)
    definition = build_definition(bucket=bucket, region=region, role_arn=role_arn, package_group=group,
                                  sklearn_image=sklearn_image(region), release_prefix=prefix,
                                  train_on=a.train_on)
    sm = session.client("sagemaker")
    upsert_pipeline(sm, definition, role_arn)
    arn = sm.start_pipeline_execution(
        PipelineName=PIPELINE_NAME,
        PipelineExecutionDisplayName=f"release-{a.model_version}".replace(".", "-")[:80],
        PipelineParameters=[
            {"Name": "ModelVersion", "Value": a.model_version},
            {"Name": "SimulateBadModel", "Value": "true" if a.simulate_bad_model else "false"},
            {"Name": "TrainingInstanceType", "Value": a.training_instance_type},
        ],
    )["PipelineExecutionArn"]
    print(f"Started {arn}")
    if not a.wait:
        return 0
    status = wait(sm, arn)
    print(f"Pipeline execution finished: {status}")
    return 0 if status == "Succeeded" else 1


if __name__ == "__main__":
    sys.exit(main())
