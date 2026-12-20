"""Evaluate a trained model on the held-out test set and write evaluation.json.

The report uses the SageMaker Model Registry "ModelQuality" statistics layout so it can be
attached to the registered model package, and the pipeline ConditionStep reads
multiclass_classification_metrics.macro_f1.value / swing_recall.value from it.
"""

import argparse
import json
import tarfile
import tempfile
from pathlib import Path

import joblib
import pandas as pd
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score, precision_score, recall_score

try:
    from common import FEATURE_COLUMNS, LABEL_COLUMN, LABELS, MIN_MACRO_F1, MIN_SWING_RECALL
except ImportError:
    from ml_pipeline.code.common import FEATURE_COLUMNS, LABEL_COLUMN, LABELS, MIN_MACRO_F1, MIN_SWING_RECALL


def load_model_dir(model_path):
    path = Path(model_path)
    if path.is_dir() and (path / "model.joblib").exists():
        return path
    tarball = path if path.suffix == ".gz" else path / "model.tar.gz"
    out = Path(tempfile.mkdtemp())
    with tarfile.open(tarball) as tar:
        tar.extractall(out)
    return out


def evaluate(model_path, test_path, min_f1=MIN_MACRO_F1, min_swing_recall=MIN_SWING_RECALL):
    model_dir = load_model_dir(model_path)
    model = joblib.load(model_dir / "model.joblib")
    metadata = json.loads((model_dir / "metadata.json").read_text())
    test_path = Path(test_path)
    if test_path.is_dir():
        test_path = test_path / "test.csv"
    df = pd.read_csv(test_path)
    y_true = df[LABEL_COLUMN].map(LABELS.index)
    y_pred = model.predict(df[FEATURE_COLUMNS])

    macro_f1 = float(f1_score(y_true, y_pred, average="macro"))
    swing_recall = float(recall_score(y_true, y_pred, pos_label=0))
    passed = macro_f1 >= min_f1 and swing_recall >= min_swing_recall
    return {
        "multiclass_classification_metrics": {
            "macro_f1": {"value": round(macro_f1, 4), "standard_deviation": "NaN"},
            "swing_recall": {"value": round(swing_recall, 4), "standard_deviation": "NaN"},
            "stronghold_precision": {"value": round(float(precision_score(y_true, y_pred, pos_label=1, zero_division=0)), 4),
                                     "standard_deviation": "NaN"},
            "accuracy": {"value": round(float(accuracy_score(y_true, y_pred)), 4), "standard_deviation": "NaN"},
            "confusion_matrix": confusion_matrix(y_true, y_pred).tolist(),
        },
        "release_gate": {
            "min_macro_f1": min_f1,
            "min_swing_recall": min_swing_recall,
            "decision": "PASS" if passed else "REJECT",
        },
        "model": metadata,
        "test_rows": int(len(df)),
    }


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--model", default="/opt/ml/processing/model")
    p.add_argument("--test", default="/opt/ml/processing/test")
    p.add_argument("--report", default="/opt/ml/processing/evaluation/evaluation.json")
    p.add_argument("--min-f1", type=float, default=MIN_MACRO_F1)
    p.add_argument("--min-swing-recall", type=float, default=MIN_SWING_RECALL)
    a = p.parse_args()
    report = evaluate(a.model, a.test, a.min_f1, a.min_swing_recall)
    Path(a.report).parent.mkdir(parents=True, exist_ok=True)
    Path(a.report).write_text(json.dumps(report, indent=2))
    print(json.dumps(report))


if __name__ == "__main__":
    main()
