"""SageMaker Pipelines definition: Train -> Evaluate -> Gate -> Register (PendingManualApproval).

The JSON layout follows the workshop's `scripts/pipeline-definition.py` (reused pattern,
see README "Attribution"), adapted to:
  * the AWS-managed scikit-learn framework container (no custom Docker image to build),
  * a two-metric release gate (macro-F1 and swing recall) exposed as pipeline parameters,
  * a SimulateBadModel parameter that proves the gate rejects a failing candidate in the cloud.
"""

from __future__ import annotations

import json

PIPELINE_NAME = "election-desk-race-classifier"
SKLEARN_FRAMEWORK_VERSION = "1.4-2"


def build_definition(*, bucket: str, region: str, role_arn: str, package_group: str,
                     sklearn_image: str, release_prefix: str, train_on: str = "training") -> dict:
    """release_prefix e.g. 'releases/v1' - holds code/, sourcedir.tar.gz and data/ for the run.

    train_on="processing" runs the same train.py in a Processing job (ml.t3.medium) for accounts
    whose training-instance quotas are all 0; the rest of the pipeline is identical.
    """
    s3 = f"s3://{bucket}/{release_prefix}"
    model_uri = {"Get": "Steps.TrainModel.ModelArtifacts.S3ModelArtifacts"}
    if train_on == "processing":
        model_uri = {"Std:Join": {"On": "/", "Values": [
            f"s3://{bucket}/training-output", {"Get": "Execution.PipelineExecutionId"}, "model.tar.gz"]}}
    report_prefix = {"Std:Join": {"On": "/", "Values": [
        f"s3://{bucket}/evaluation-output", {"Get": "Execution.PipelineExecutionId"}]}}
    report_uri = {"Std:Join": {"On": "/", "Values": [
        f"s3://{bucket}/evaluation-output", {"Get": "Execution.PipelineExecutionId"}, "evaluation.json"]}}

    training = {
        "Name": "TrainModel",
        "Type": "Training",
        "Arguments": {
            "RoleArn": role_arn,
            "AlgorithmSpecification": {"TrainingImage": sklearn_image, "TrainingInputMode": "File"},
            "HyperParameters": {
                "sagemaker_program": json.dumps("train.py"),
                "sagemaker_submit_directory": json.dumps(f"{s3}/sourcedir.tar.gz"),
                "sagemaker_region": json.dumps(region),
                "sagemaker_container_log_level": "20",
                "model-version": {"Get": "Parameters.ModelVersion"},
                "simulate-bad-model": {"Get": "Parameters.SimulateBadModel"},
            },
            "InputDataConfig": [{
                "ChannelName": "train",
                "ContentType": "text/csv",
                "DataSource": {"S3DataSource": {
                    "S3DataType": "S3Prefix", "S3Uri": f"{s3}/data/train",
                    "S3DataDistributionType": "FullyReplicated"}},
            }],
            "OutputDataConfig": {"S3OutputPath": f"s3://{bucket}/training-output"},
            "ResourceConfig": {"InstanceType": {"Get": "Parameters.TrainingInstanceType"},
                               "InstanceCount": 1, "VolumeSizeInGB": 5},
            "StoppingCondition": {"MaxRuntimeInSeconds": 900},
        },
    }

    def proc_input(name: str, uri) -> dict:
        return {"InputName": name, "S3Input": {
            "S3Uri": uri, "LocalPath": f"/opt/ml/processing/{name}", "S3DataType": "S3Prefix",
            "S3InputMode": "File", "S3DataDistributionType": "FullyReplicated"}}

    if train_on == "processing":
        training = {
            "Name": "TrainModel",
            "Type": "Processing",
            "Arguments": {
                "RoleArn": role_arn,
                "AppSpecification": {
                    "ImageUri": sklearn_image,
                    "ContainerEntrypoint": ["python3", "/opt/ml/processing/code/train_processing.py"],
                    "ContainerArguments": [
                        "--train", "/opt/ml/processing/train",
                        "--output", "/opt/ml/processing/model",
                        "--model-version", {"Get": "Parameters.ModelVersion"},
                        "--simulate-bad-model", {"Get": "Parameters.SimulateBadModel"},
                    ],
                },
                "ProcessingInputs": [proc_input("train", f"{s3}/data/train"), proc_input("code", f"{s3}/code")],
                "ProcessingOutputConfig": {"Outputs": [{"OutputName": "model", "S3Output": {
                    "S3Uri": {"Std:Join": {"On": "/", "Values": [
                        f"s3://{bucket}/training-output", {"Get": "Execution.PipelineExecutionId"}]}},
                    "LocalPath": "/opt/ml/processing/model", "S3UploadMode": "EndOfJob"}}]},
                "ProcessingResources": {"ClusterConfig": {
                    "InstanceCount": 1, "InstanceType": "ml.t3.medium", "VolumeSizeInGB": 5}},
                "StoppingCondition": {"MaxRuntimeInSeconds": 900},
            },
        }

    evaluation = {
        "Name": "EvaluateModel",
        "Type": "Processing",
        "PropertyFiles": [{"PropertyFileName": "EvaluationReport", "OutputName": "evaluation",
                           "FilePath": "evaluation.json"}],
        "Arguments": {
            "RoleArn": role_arn,
            "AppSpecification": {
                "ImageUri": sklearn_image,
                "ContainerEntrypoint": ["python3", "/opt/ml/processing/code/evaluate.py"],
                "ContainerArguments": [
                    "--model", "/opt/ml/processing/model/model.tar.gz",
                    "--test", "/opt/ml/processing/test",
                    "--report", "/opt/ml/processing/evaluation/evaluation.json",
                ],
            },
            "ProcessingInputs": [
                proc_input("model", model_uri),
                proc_input("test", f"{s3}/data/test"),
                proc_input("code", f"{s3}/code"),
            ],
            "ProcessingOutputConfig": {"Outputs": [{"OutputName": "evaluation", "S3Output": {
                "S3Uri": report_prefix, "LocalPath": "/opt/ml/processing/evaluation",
                "S3UploadMode": "EndOfJob"}}]},
            "ProcessingResources": {"ClusterConfig": {
                "InstanceCount": 1, "InstanceType": "ml.t3.medium", "VolumeSizeInGB": 5}},
            "StoppingCondition": {"MaxRuntimeInSeconds": 900},
        },
    }

    if train_on == "processing":  # model_uri is a plain path here, so declare the ordering explicitly
        evaluation["DependsOn"] = ["TrainModel"]

    register = {
        "Name": "RegisterCandidate",
        "Type": "RegisterModel",
        "Arguments": {
            "ModelPackageGroupName": package_group,
            "ModelPackageDescription": "Election desk race classifier (passed evaluation gate)",
            "ModelApprovalStatus": "PendingManualApproval",
            "CustomerMetadataProperties": {
                "ModelVersion": {"Get": "Parameters.ModelVersion"},
                "ReleaseGate": "macro_f1 at least 0.80 and swing_recall at least 0.70",  # no < > allowed
            },
            "InferenceSpecification": {
                "Containers": [{
                    "Image": sklearn_image,
                    "ModelDataUrl": model_uri,
                    "Environment": {
                        "SAGEMAKER_PROGRAM": "inference.py",
                        "SAGEMAKER_SUBMIT_DIRECTORY": "/opt/ml/model/code",
                        # Serverless containers run as a non-root user, so the container's
                        # `pip install` of the code lands in a user site that is not on sys.path.
                        # Putting the code dir on PYTHONPATH makes `import inference` work.
                        "PYTHONPATH": "/opt/ml/model/code",
                        "SAGEMAKER_CONTAINER_LOG_LEVEL": "20",
                        "SAGEMAKER_REGION": region,
                    },
                }],
                "SupportedContentTypes": ["application/json"],
                "SupportedResponseMIMETypes": ["application/json"],
                "SupportedRealtimeInferenceInstanceTypes": ["ml.t2.medium", "ml.m5.large"],
            },
            "ModelMetrics": {"ModelQuality": {"Statistics": {
                "ContentType": "application/json", "S3Uri": report_uri}}},
        },
    }

    def metric(path: str) -> dict:
        return {"Std:JsonGet": {
            "PropertyFile": {"Get": "Steps.EvaluateModel.PropertyFiles.EvaluationReport"},
            "Path": f"multiclass_classification_metrics.{path}.value"}}

    gate = {
        "Name": "CheckReleaseCriteria",
        "Type": "Condition",
        "Arguments": {
            "Conditions": [  # all conditions must hold (logical AND)
                {"Type": "GreaterThanOrEqualTo", "LeftValue": metric("macro_f1"),
                 "RightValue": {"Get": "Parameters.MinimumMacroF1"}},
                {"Type": "GreaterThanOrEqualTo", "LeftValue": metric("swing_recall"),
                 "RightValue": {"Get": "Parameters.MinimumSwingRecall"}},
            ],
            "IfSteps": [register],
            "ElseSteps": [{
                "Name": "RejectBelowThreshold",
                "Type": "Fail",
                "Arguments": {"ErrorMessage": "Candidate failed the release gate "
                                              "(macro-F1 >= 0.80 and swing recall >= 0.70). Not registered."},
            }],
        },
    }

    return {
        "Version": "2020-12-01",
        "Metadata": {},
        "Parameters": [
            {"Name": "ModelVersion", "Type": "String", "DefaultValue": "v1"},
            {"Name": "SimulateBadModel", "Type": "String", "DefaultValue": "false"},
            {"Name": "MinimumMacroF1", "Type": "Float", "DefaultValue": 0.80},
            {"Name": "MinimumSwingRecall", "Type": "Float", "DefaultValue": 0.70},
            {"Name": "TrainingInstanceType", "Type": "String", "DefaultValue": "ml.m5.large"},
        ],
        "PipelineExperimentConfig": {
            "ExperimentName": {"Get": "Execution.PipelineName"},
            "TrialName": {"Get": "Execution.PipelineExecutionId"},
        },
        "Steps": [training, evaluation, gate],
    }
