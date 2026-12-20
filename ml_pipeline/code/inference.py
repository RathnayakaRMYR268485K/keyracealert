"""SageMaker scikit-learn serving handlers (model_fn / input_fn / predict_fn / output_fn).

Request:  {"features": {"turnout_pct": .., ...}}  or  {"instances": [{...}, ...]}
Response: {"predictions": [{"label": .., "probability": .., "class_id": ..}], "modelVersion": ..}
"""

import json
from pathlib import Path

import joblib
import pandas as pd

try:
    from common import FEATURE_COLUMNS, LABELS
except ImportError:
    from ml_pipeline.code.common import FEATURE_COLUMNS, LABELS


def model_fn(model_dir):
    model_dir = Path(model_dir)
    metadata = json.loads((model_dir / "metadata.json").read_text())
    return {"model": joblib.load(model_dir / "model.joblib"), "metadata": metadata}


def input_fn(request_body, content_type="application/json"):
    if content_type != "application/json":
        raise ValueError(f"Unsupported content type: {content_type}")
    payload = json.loads(request_body) if isinstance(request_body, (str, bytes, bytearray)) else request_body
    instances = payload.get("instances") or [payload.get("features")]
    if not instances or any(not isinstance(i, dict) for i in instances):
        raise ValueError("Body must contain 'features' (object) or 'instances' (list of objects)")
    missing = [c for c in FEATURE_COLUMNS if c not in instances[0]]
    if missing:
        raise ValueError(f"Missing features: {missing}")
    frame = pd.DataFrame(instances)[FEATURE_COLUMNS].astype(float)
    if frame.isna().any().any():
        raise ValueError("Features must be numeric")
    return frame


def predict_fn(frame, artefacts):
    model = artefacts["model"]
    proba = model.predict_proba(frame)
    out = []
    for row in proba:
        class_id = int(row.argmax())
        out.append({"label": LABELS[class_id], "class_id": class_id, "probability": round(float(row[class_id]), 4)})
    return {"predictions": out, "modelVersion": artefacts["metadata"]["model_version"]}


def output_fn(prediction, accept="application/json"):
    return json.dumps(prediction), "application/json"
