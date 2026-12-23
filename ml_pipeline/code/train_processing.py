"""Run train.py inside a SageMaker Processing job and package model.tar.gz.

New AWS accounts often have a 0 quota for every CPU training instance while still allowing
ml.t3.medium processing jobs. With `--train-on processing` the pipeline's TrainModel step is a
Processing step that runs this wrapper: same train.py, same artifact layout as a Training job
(model.joblib, metadata.json, code/ inside model.tar.gz), so evaluation, the gate, the Model
Registry and serving are unchanged.
"""

import argparse
import tarfile
import tempfile
from pathlib import Path

from train import parse_args, train


def main(argv=None):
    p = argparse.ArgumentParser()
    p.add_argument("--train", default="/opt/ml/processing/train")
    p.add_argument("--output", default="/opt/ml/processing/model")
    p.add_argument("--model-version", default="v1")
    p.add_argument("--simulate-bad-model", default="false")
    a = p.parse_args(argv)
    with tempfile.TemporaryDirectory() as tmp:
        model_dir = train(parse_args(["--train", a.train, "--model-dir", tmp,
                                      "--model-version", a.model_version,
                                      "--simulate-bad-model", a.simulate_bad_model]))
        out = Path(a.output)
        out.mkdir(parents=True, exist_ok=True)
        with tarfile.open(out / "model.tar.gz", "w:gz") as tar:
            for item in sorted(Path(model_dir).iterdir()):
                tar.add(item, arcname=item.name)
    print(f"wrote {out / 'model.tar.gz'}")


if __name__ == "__main__":
    main()
