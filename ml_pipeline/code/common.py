"""Shared constants and feature engineering for training, evaluation and inference.

Kept dependency-free (stdlib only) and Python 3.9+ compatible because the same file
runs inside the AWS SageMaker scikit-learn container and in the local app.
"""

FEATURE_COLUMNS = [
    "turnout_pct",        # total polled / registered voters, in %
    "postal_vote_ratio",  # district postal valid votes / district valid votes (1.0 for a postal result)
    "top2_margin_pct",    # (leader - runner-up) / valid votes, in percentage points
    "others_share_pct",   # share of valid votes outside the top four candidates, in %
    "rejected_pct",       # rejected / total polled, in %
]
LABEL_COLUMN = "label"
POSITIVE_LABEL = "High-Margin Stronghold"
NEGATIVE_LABEL = "Tight Contest / Swing Division"
LABELS = [NEGATIVE_LABEL, POSITIVE_LABEL]  # index == encoded class id

# Release criteria (also exposed as SageMaker Pipeline parameters).
MIN_MACRO_F1 = 0.80
MIN_SWING_RECALL = 0.70

VOTE_KEYS = ["akd_votes", "sajith_votes", "ranil_votes", "namal_votes", "others_votes"]


def compute_features(row, postal_vote_ratio):
    """Build the model feature dict from one election result row (dict-like)."""
    votes = [float(row[k]) for k in VOTE_KEYS]
    valid = sum(votes) or 1.0
    top4 = sorted(votes[:4], reverse=True)
    polled = float(row.get("total_polled") or (valid + float(row["rejected_votes"])))
    registered = float(row["registered_voters"]) or 1.0
    return {
        "turnout_pct": round(100.0 * polled / registered, 3),
        "postal_vote_ratio": round(float(postal_vote_ratio), 4),
        "top2_margin_pct": round(100.0 * (top4[0] - top4[1]) / valid, 3),
        "others_share_pct": round(100.0 * votes[4] / valid, 3),
        "rejected_pct": round(100.0 * float(row["rejected_votes"]) / (polled or 1.0), 3),
    }


def to_bool(value):
    return str(value).strip().lower() in {"1", "true", "yes", "on"}
