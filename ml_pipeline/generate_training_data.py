"""Generate the synthetic historical training/test set for the race classifier.

Each row is a fabricated polling-division result from a *previous* (simulated)
election cycle, labelled by an analyst rubric:

    High-Margin Stronghold  if margin >= 8 pp + 0.25 x (share of minor candidates)
                            and turnout >= 55 % (fragmented or low-turnout races are less secure)
    Tight Contest / Swing   otherwise

5 % label noise models analyst disagreement, so the task is learnable but not trivial.
Output: data/training/train.csv and data/training/test.csv (stratified 75/25 split).
"""

from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from ml_pipeline.code.common import FEATURE_COLUMNS, LABEL_COLUMN, NEGATIVE_LABEL, POSITIVE_LABEL  # noqa: E402

OUT_DIR = ROOT / "data" / "training"


def generate(n: int = 2400, seed: int = 7) -> pd.DataFrame:
    rng = np.random.default_rng(seed)
    is_postal = rng.random(n) < 0.12
    leader = rng.uniform(0.30, 0.68, n)
    runner_up = (leader - rng.beta(1.2, 4.0, n) * 0.55).clip(0.08)
    others = rng.uniform(0.01, 0.30, n) * (1 - leader)
    turnout = np.where(is_postal, rng.uniform(80, 93, n), rng.normal(74, 6, n).clip(50, 90))
    postal_ratio = np.where(is_postal, 1.0, rng.uniform(0.02, 0.07, n))
    rejected = rng.uniform(1.0, 4.0, n)
    margin = 100 * (leader - runner_up)

    stronghold = (margin >= 8 + 0.25 * 100 * others) & (turnout >= 55)
    noise = rng.random(n) < 0.05
    stronghold = np.where(noise, ~stronghold, stronghold)

    df = pd.DataFrame({
        "turnout_pct": turnout.round(3),
        "postal_vote_ratio": postal_ratio.round(4),
        "top2_margin_pct": margin.round(3),
        "others_share_pct": (100 * others).round(3),
        "rejected_pct": rejected.round(3),
        LABEL_COLUMN: np.where(stronghold, POSITIVE_LABEL, NEGATIVE_LABEL),
    })
    return df[FEATURE_COLUMNS + [LABEL_COLUMN]]


def split(df: pd.DataFrame, seed: int = 7) -> tuple[pd.DataFrame, pd.DataFrame]:
    test = df.groupby(LABEL_COLUMN, group_keys=False).sample(frac=0.25, random_state=seed)
    return df.drop(test.index), test


def main() -> None:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    train, test = split(generate())
    train.to_csv(OUT_DIR / "train.csv", index=False)
    test.to_csv(OUT_DIR / "test.csv", index=False)
    print(f"train={len(train)} test={len(test)}")
    print(train[LABEL_COLUMN].value_counts().to_string())


if __name__ == "__main__":
    main()
