"""Local test of the evaluation-based registration gate.

Runs the *same* train.py and evaluate.py that the SageMaker Pipeline runs, then applies the
same release criteria as the pipeline ConditionStep:

    macro-F1 >= 0.80  AND  Tight-Contest (swing) recall >= 0.70

    python ml_pipeline/local_eval_test.py                       # good model -> PASS, exit 0
    python ml_pipeline/local_eval_test.py --simulate-bad-model  # degenerate model -> REJECT, exit 1

A log line and the evaluation report are written to evidence/ for the submission.
"""

from __future__ import annotations

import argparse
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from ml_pipeline.code import evaluate as ev  # noqa: E402
from ml_pipeline.code import train as tr  # noqa: E402
from ml_pipeline.code.common import MIN_MACRO_F1, MIN_SWING_RECALL  # noqa: E402


def run(simulate_bad: bool, min_f1: float = MIN_MACRO_F1, min_swing_recall: float = MIN_SWING_RECALL,
        model_dir: Path | None = None) -> dict:
    data_dir = ROOT / "data" / "training"
    if not (data_dir / "train.csv").exists():
        from ml_pipeline import generate_training_data
        generate_training_data.main()
    model_dir = model_dir or ROOT / "artifacts" / ("model-bad" if simulate_bad else "model")
    tr.train(tr.parse_args([
        "--train", str(data_dir), "--model-dir", str(model_dir),
        "--model-version", "local-bad-candidate" if simulate_bad else "local-v1",
        "--simulate-bad-model", str(simulate_bad).lower(),
    ]))
    return ev.evaluate(model_dir, data_dir, min_f1, min_swing_recall)


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--simulate-bad-model", action="store_true")
    p.add_argument("--min-f1", type=float, default=MIN_MACRO_F1)
    p.add_argument("--min-swing-recall", type=float, default=MIN_SWING_RECALL)
    a = p.parse_args(argv)

    report = run(a.simulate_bad_model, a.min_f1, a.min_swing_recall)
    m = report["multiclass_classification_metrics"]
    decision = report["release_gate"]["decision"]
    lines = [
        f"[{datetime.now(timezone.utc).isoformat(timespec='seconds')}] LOCAL EVALUATION GATE",
        f"  candidate        : {report['model']['model_version']} ({report['model']['algorithm']})",
        f"  macro-F1         : {m['macro_f1']['value']:.4f}  (required >= {a.min_f1})",
        f"  swing recall     : {m['swing_recall']['value']:.4f}  (required >= {a.min_swing_recall})",
        f"  confusion matrix : {m['confusion_matrix']}",
        f"  DECISION         : {decision}",
        "  -> " + ("candidate would be registered as PendingManualApproval"
                   if decision == "PASS" else
                   "candidate REJECTED: not registered in SageMaker Model Registry (pipeline FailStep)"),
    ]
    text = "\n".join(lines)
    print(text)
    evidence = ROOT / "evidence"
    evidence.mkdir(exist_ok=True)
    stem = "local_eval_bad_model" if a.simulate_bad_model else "local_eval_good_model"
    (evidence / f"{stem}.log").write_text(text + "\n")
    (evidence / f"{stem}.json").write_text(json.dumps(report, indent=2))
    return 0 if decision == "PASS" else 1


if __name__ == "__main__":
    sys.exit(main())
