"""Load the 182-result sequence and compute national / district tallies at any point in the night."""

from __future__ import annotations

from functools import lru_cache
from pathlib import Path

import pandas as pd

from backend.election_meta import CANDIDATE_SHORT, CANDIDATE_SURNAME, CANDIDATES, DISTRICTS, VOTE_COLUMNS
from ml_pipeline.code.common import compute_features

ROOT = Path(__file__).resolve().parents[1]
DATA_PATH = ROOT / "data" / "election_sequence.csv"
KEYS = [c.replace("_votes", "") for c in VOTE_COLUMNS]  # akd, sajith, ranil, namal, others


@lru_cache(maxsize=1)
def load_sequence(path: str = str(DATA_PATH)) -> pd.DataFrame:
    if not Path(path).exists():
        from scripts.prepare_full_dataset import main as prepare
        prepare([])
    df = pd.read_csv(path).sort_values("release_order").reset_index(drop=True)
    # district postal share, used as the postal_vote_ratio feature for polling division rows
    postal = df[df.result_type == "Postal Votes"].set_index("district")["valid_votes"]
    district_valid = df.groupby("district")["valid_votes"].sum()
    ratio = (postal / district_valid).to_dict()
    df["postal_vote_ratio"] = [1.0 if t == "Postal Votes" else round(ratio[d], 4)
                               for d, t in zip(df["district"], df["result_type"])]
    return df


def vote_breakdown(votes: pd.Series | dict) -> list[dict]:
    total = sum(float(votes[c]) for c in VOTE_COLUMNS) or 1.0
    return [{"key": k, "name": CANDIDATES[k], "short": CANDIDATE_SHORT[k], "votes": int(votes[c]),
             "pct": round(100.0 * float(votes[c]) / total, 2)} for k, c in zip(KEYS, VOTE_COLUMNS)]


def key_race_card(row: pd.Series) -> dict:
    """What the CNN-style Key Race Alert shows for one result: title and ranked candidate rows."""
    is_postal = row["result_type"] == "Postal Votes"
    ranked = sorted(vote_breakdown(row), key=lambda b: b["votes"], reverse=True)
    lead = ranked[0]["votes"] - ranked[1]["votes"]
    for i, b in enumerate(ranked):
        b["ahead"] = lead if i == 0 else 0
    return {"title": f"{row['district']} Postal" if is_postal else str(row["division"]),
            "subtitle": f"{row['district']} District" + (" · Postal Votes" if is_postal else " · Polling Division"),
            "rows": ranked}


def row_facts(row: pd.Series) -> dict:
    """Ground-truth facts for one result: what the FM may say, and what output checks verify."""
    bd = vote_breakdown(row)
    ranked = sorted(bd, key=lambda b: b["votes"], reverse=True)
    leader, runner = ranked[0], ranked[1]
    is_postal = row["result_type"] == "Postal Votes"
    return {
        "result_id": row["result_id"],
        "release_order": int(row["release_order"]),
        "area": row["display_name"],
        "area_short": f"{row['district']} postal vote" if is_postal else row["division"],
        "district": row["district"],
        "result_type": row["result_type"],
        "leader_name": leader["name"],
        "leader_short": CANDIDATE_SURNAME[leader["key"]],
        "leader_share_pct": leader["pct"],
        "runner_up_name": runner["name"],
        "runner_up_share_pct": runner["pct"],
        "margin_pct": round(leader["pct"] - runner["pct"], 2),
        "top2_margin_pct": round(leader["pct"] - runner["pct"], 2),
        "turnout_pct": float(row["turnout_pct"]),
        "valid_votes": int(row["valid_votes"]),
    }


def features_for(row: pd.Series) -> dict:
    return compute_features(row.to_dict(), row["postal_vote_ratio"])


def national_tally(df: pd.DataFrame, upto_idx: int) -> dict:
    part = df.iloc[: upto_idx + 1]
    totals = part[VOTE_COLUMNS].sum()
    bd = vote_breakdown(totals)
    leader = max(bd, key=lambda b: b["votes"])
    return {"counted": len(part), "total": len(df), "valid_votes": int(totals.sum()), "breakdown": bd,
            "leader": leader["name"], "leader_share_pct": leader["pct"],
            "districts_reporting": int(part["district"].nunique())}


def national_summary(nat: dict) -> dict:
    return {"counted": nat["counted"], "leader": nat["leader"], "leader_share_pct": nat["leader_share_pct"]}


def district_tally(df: pd.DataFrame, upto_idx: int, district: str) -> dict:
    part = df.iloc[: upto_idx + 1]
    part = part[part["district"] == district]
    total_results = len(DISTRICTS[district]["divisions"]) + 1
    totals = part[VOTE_COLUMNS].sum() if len(part) else pd.Series({c: 0 for c in VOTE_COLUMNS})
    bd = vote_breakdown(totals) if len(part) else [dict(b, votes=0, pct=0.0) for b in vote_breakdown({c: 1 for c in VOTE_COLUMNS})]
    leader = max(bd, key=lambda b: b["votes"]) if len(part) else None
    return {"district": district, "reported": len(part), "total": total_results, "breakdown": bd,
            "leader": leader["name"] if leader else None, "leader_key": leader["key"] if leader else None,
            "valid_votes": int(totals.sum()), "reported_names": part["division"].tolist()}


def all_district_tallies(df: pd.DataFrame, upto_idx: int) -> list[dict]:
    return [district_tally(df, upto_idx, d) for d in DISTRICTS]
