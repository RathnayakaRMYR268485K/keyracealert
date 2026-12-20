"""Train the race classifier (runs in the SageMaker scikit-learn container or locally).

SageMaker passes hyperparameters as CLI flags and data/model paths through SM_* env vars.
`--simulate-bad-model true` deliberately trains a degenerate model (random guesses) so the
evaluation gate can be shown rejecting it, both locally and in the cloud pipeline.
"""

import argparse
import json
import os
import shutil
from datetime import datetime, timezone
from pathlib import Path

import joblib
import pandas as pd
from sklearn.dummy import DummyClassifier
from sklearn.ensemble import RandomForestClassifier
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import StandardScaler

try:  # SageMaker container: code dir is on sys.path
    from common import FEATURE_COLUMNS, LABEL_COLUMN, LABELS, to_bool
except ImportError:  # local package import
    from ml_pipeline.code.common import FEATURE_COLUMNS, LABEL_COLUMN, LABELS, to_bool

CODE_FILES = ["inference.py", "common.py"]


def parse_args(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--model-version", default=os.environ.get("MODEL_VERSION", "local-dev"))
    p.add_argument("--simulate-bad-model", default="false")
    p.add_argument("--n-estimators", type=int, default=200)
    p.add_argument("--max-depth", type=int, default=6)
    p.add_argument("--train", default=os.environ.get("SM_CHANNEL_TRAIN", "data/training"))
    p.add_argument("--model-dir", default=os.environ.get("SM_MODEL_DIR", "artifacts/model"))
    return p.parse_args(argv)


def build_model(simulate_bad, n_estimators, max_depth):
    if simulate_bad:
        # Guessing uniformly at random: macro-F1 lands around 0.5, well under the gate.
        return Pipeline([("clf", DummyClassifier(strategy="uniform", random_state=1))])
    return Pipeline([
        ("scale", StandardScaler()),
        ("clf", RandomForestClassifier(n_estimators=n_estimators, max_depth=max_depth,
                                       class_weight="balanced", random_state=42)),
    ])


def train(args):
    simulate_bad = to_bool(args.simulate_bad_model)
    train_path = Path(args.train)
    if train_path.is_dir():
        train_path = train_path / "train.csv"
    df = pd.read_csv(train_path)
    X = df[FEATURE_COLUMNS]
    y = df[LABEL_COLUMN].map(LABELS.index)

    model = build_model(simulate_bad, args.n_estimators, args.max_depth)
    model.fit(X, y)

    model_dir = Path(args.model_dir)
    (model_dir / "code").mkdir(parents=True, exist_ok=True)
    joblib.dump(model, model_dir / "model.joblib")
    metadata = {
        "model_version": str(args.model_version),
        "simulated_bad_model": simulate_bad,
        "algorithm": type(model.steps[-1][1]).__name__,
        "features": FEATURE_COLUMNS,
        "labels": LABELS,
        "trained_rows": int(len(df)),
        "trained_at": datetime.now(timezone.utc).isoformat(),
    }
    (model_dir / "metadata.json").write_text(json.dumps(metadata, indent=2))
    here = Path(__file__).resolve().parent
    for name in CODE_FILES:  # inference code travels inside model.tar.gz (SAGEMAKER_SUBMIT_DIRECTORY)
        shutil.copy(here / name, model_dir / "code" / name)
    print(json.dumps({"event": "training_complete", **metadata}))
    return model_dir


if __name__ == "__main__":
    train(parse_args())
