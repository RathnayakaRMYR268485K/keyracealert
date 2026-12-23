import dataclasses
import json

from backend.config import load_settings
from backend.local_inference_server import start_server
from backend.ml_client import MLClient
from ml_pipeline.local_eval_test import run
from ml_pipeline.pipeline_definition import build_definition

FEATURES = {"turnout_pct": 75.0, "postal_vote_ratio": 0.05, "top2_margin_pct": 25.0,
            "others_share_pct": 3.0, "rejected_pct": 2.0}


def test_good_model_passes_gate(tmp_path):
    report = run(simulate_bad=False, model_dir=tmp_path / "good")
    assert report["release_gate"]["decision"] == "PASS"
    assert report["multiclass_classification_metrics"]["macro_f1"]["value"] >= 0.80


def test_bad_model_is_rejected(tmp_path):
    report = run(simulate_bad=True, model_dir=tmp_path / "bad")
    assert report["release_gate"]["decision"] == "REJECT"
    assert report["multiclass_classification_metrics"]["macro_f1"]["value"] < 0.80


def test_api_key_is_enforced():
    s = dataclasses.replace(load_settings(), ml_mode="local", local_api_key="test-key-123")
    server = start_server(s.local_api_key, 0)
    try:
        client = MLClient(s, local_url=f"http://127.0.0.1:{server.server_address[1]}/predict")
        pred = client.predict(FEATURES)
        assert pred.status == "OK" and pred.label == "High-Margin Stronghold" and pred.model_version
        probe = client.unauthenticated_probe(FEATURES)
        assert probe["status"] == 403 and probe["rejected"]
        wrong = dataclasses.replace(s, local_api_key="wrong")
        bad = MLClient(wrong, local_url=client.local_url).predict(FEATURES)
        assert bad.status == "ERROR" and bad.http_status == 403
    finally:
        server.shutdown()


def test_pipeline_definition_gate_and_registration():
    d = build_definition(bucket="b", region="us-east-1", role_arn="arn:aws:iam::123456789012:role/r",
                         package_group="g", sklearn_image="img", release_prefix="releases/v1")
    json.dumps(d)
    names = [s["Name"] for s in d["Steps"]]
    assert names == ["TrainModel", "EvaluateModel", "CheckReleaseCriteria"]
    gate = d["Steps"][2]["Arguments"]
    assert [c["RightValue"]["Get"] for c in gate["Conditions"]] == ["Parameters.MinimumMacroF1",
                                                                     "Parameters.MinimumSwingRecall"]
    assert gate["IfSteps"][0]["Arguments"]["ModelApprovalStatus"] == "PendingManualApproval"
    assert gate["ElseSteps"][0]["Type"] == "Fail"
    params = {p["Name"]: p["DefaultValue"] for p in d["Parameters"]}
    assert params["MinimumMacroF1"] == 0.80


def test_pipeline_definition_processing_training_fallback():
    d = build_definition(bucket="b", region="ap-south-1", role_arn="arn:aws:iam::123456789012:role/r",
                         package_group="g", sklearn_image="img", release_prefix="releases/v1",
                         train_on="processing")
    train = d["Steps"][0]
    assert train["Name"] == "TrainModel" and train["Type"] == "Processing"
    assert train["Arguments"]["ProcessingResources"]["ClusterConfig"]["InstanceType"] == "ml.t3.medium"
    model_input = d["Steps"][1]["Arguments"]["ProcessingInputs"][0]["S3Input"]["S3Uri"]
    assert model_input["Std:Join"]["Values"][-1] == "model.tar.gz"
    assert d["Steps"][1]["DependsOn"] == ["TrainModel"]


def test_train_processing_wrapper_packages_model(tmp_path):
    import sys
    import tarfile
    sys.path.insert(0, "ml_pipeline/code")
    import train_processing
    train_processing.main(["--train", "data/training", "--output", str(tmp_path), "--model-version", "t"])
    names = tarfile.open(tmp_path / "model.tar.gz").getnames()
    assert {"model.joblib", "metadata.json", "code"} <= set(names)
