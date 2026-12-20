"""Build data/election_sequence.csv: 182 results across all 22 districts.

Modes:

1. Real results (default): ingests data/raw/adaderana_presidential_2024_divisions.csv,
   the final 2024 Presidential Election results for all 160 polling divisions and
   22 postal results as published at https://election.adaderana.lk/presidential-election-2024/
   (collected 2026-12-20; national totals match the official result exactly).

       python scripts/prepare_full_dataset.py

2. Any other approved CSV with the same columns (aliases in COLUMN_ALIASES accepted):

       python scripts/prepare_full_dataset.py --source path/to/results.csv

3. Offline synthetic generator (no source file needed):

       python scripts/prepare_full_dataset.py --synthetic

Release order: the chronological 2024 announcement sequence in data/raw/release_order_2024.txt
(#1 Ratnapura postal ... #182 Moneragala), matched to the result rows by assign_release_order().
Announcement times are simulated; the order is real.

Either way, every row gets a `synthetic_observer_note` containing FABRICATED
Sri Lankan PII (NIC numbers, mobile numbers, names, e-mail) so the PII masking
layer can be demonstrated. No real person's data is used.
"""

from __future__ import annotations

import argparse
import difflib
import random
import re
import sys
from datetime import datetime, timedelta
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from backend.election_meta import DISTRICTS, TOTAL_DISTRICTS, TOTAL_RESULTS, VOTE_COLUMNS, district_total_results  # noqa: E402

OUTPUT = ROOT / "data" / "election_sequence.csv"
REAL_SOURCE = ROOT / "data" / "raw" / "adaderana_presidential_2024_divisions.csv"
SEED = 2024

REQUIRED_SOURCE_COLUMNS = [
    "district", "division", "result_type", "registered_voters", "rejected_votes",
    "akd_votes", "sajith_votes", "ranil_votes", "namal_votes", "others_votes",
]
COLUMN_ALIASES = {
    "polling_division": "division",
    "electorate": "division",
    "registered": "registered_voters",
    "rejected": "rejected_votes",
    "anura_votes": "akd_votes",
    "npp_votes": "akd_votes",
    "premadasa_votes": "sajith_votes",
    "sjb_votes": "sajith_votes",
    "wickremesinghe_votes": "ranil_votes",
    "rajapaksa_votes": "namal_votes",
    "slpp_votes": "namal_votes",
    "order": "release_order",
}

OUTPUT_COLUMNS = [
    "release_order", "result_id", "district", "division", "result_type", "display_name",
    "district_total_results", "registered_voters", "total_polled", "rejected_votes", "valid_votes",
    *VOTE_COLUMNS, "turnout_pct", "announced_at", "synthetic_observer_note", "data_source",
]

# --- Fabricated PII building blocks (not real people) ---------------------------------
FIRST_NAMES = ["Kasun", "Nimali", "Tharindu", "Dilini", "Ruwan", "Sanduni", "Mohamed", "Fathima",
               "Kumaran", "Shalini", "Chaminda", "Ishara", "Pradeep", "Harini", "Nuwan", "Yamuna"]
LAST_NAMES = ["Perera", "Fernando", "Silva", "Jayasinghe", "Bandara", "Rajapakse", "Wickramasuriya",
              "Nadarajah", "Ismail", "Gunawardena", "Senanayake", "Kumarasinghe", "Ratnayake", "Dias"]
HONORIFICS = ["Mr.", "Ms.", "Mrs.", "Dr."]
OBSERVATIONS = [
    "counting concluded smoothly with all party agents present",
    "a short delay occurred while ballot boxes from remote centres arrived",
    "turnout appeared higher than the previous cycle at most centres",
    "a recount of one box was requested and completed without dispute",
    "agents from all four main candidates signed the count sheet",
    "power interruption delayed tabulation by roughly twenty minutes",
    "elderly voters were assisted under Election Commission guidelines",
    "heavy rain slowed transport of sealed boxes to the counting centre",
]


def fabricated_nic(rng: random.Random) -> str:
    """Fabricated Sri Lankan NIC: either old (9 digits + V) or new (12 digits) format."""
    year = rng.randint(1955, 2000)
    day = rng.randint(1, 365) + (500 if rng.random() < 0.5 else 0)
    serial = rng.randint(1000, 9999)
    if rng.random() < 0.5:
        return f"{str(year)[2:]}{day:03d}{serial}{rng.choice('VX')}"
    return f"{year}{day:03d}{serial}{rng.randint(0, 9)}"


def fabricated_phone(rng: random.Random) -> str:
    prefix = rng.choice(["070", "071", "072", "074", "075", "076", "077", "078"])
    body = f"{rng.randint(100, 999)} {rng.randint(1000, 9999)}"
    return rng.choice([f"{prefix} {body}", f"+94 {prefix[1:]} {body}"])


def observer_note(rng: random.Random, division: str, district: str) -> str:
    first, last = rng.choice(FIRST_NAMES), rng.choice(LAST_NAMES)
    name = f"{rng.choice(HONORIFICS)} {first} {last}"
    email = f"{first.lower()}.{last.lower()}{rng.randint(10, 99)}@observer-mail.lk"
    return (
        f"Observer {name} (NIC {fabricated_nic(rng)}, mobile {fabricated_phone(rng)}, {email}) "
        f"reports from {division}, {district}: {rng.choice(OBSERVATIONS)}."
    )


# --- Fallback generator ------------------------------------------------------------------
def _split_votes(np_rng: np.random.Generator, total: int, shares: list[float], concentration: float) -> list[int]:
    alpha = np.array(shares) * concentration
    sample = np_rng.dirichlet(alpha)
    votes = np.floor(sample * total).astype(int)
    votes[0] += total - votes.sum()
    return votes.tolist()


def generate_fallback(seed: int = SEED) -> pd.DataFrame:
    rng = random.Random(seed)
    np_rng = np.random.default_rng(seed)
    rows = []
    for district, meta in DISTRICTS.items():
        divisions = meta["divisions"]
        registered_total = meta["registered"]
        postal_registered = int(registered_total * rng.uniform(0.035, 0.05))
        weights = np_rng.dirichlet(np.ones(len(divisions)) * 8)
        for division, weight in zip(divisions, weights):
            registered = int((registered_total - postal_registered) * weight)
            turnout = rng.uniform(0.70, 0.82) if district not in {"Jaffna", "Vanni", "Batticaloa"} else rng.uniform(0.58, 0.72)
            polled = int(registered * turnout)
            rejected = int(polled * rng.uniform(0.012, 0.035))
            rows.append(dict(district=district, division=division, result_type="Polling Division",
                             registered_voters=registered, total_polled=polled, rejected_votes=rejected,
                             votes=_split_votes(np_rng, polled - rejected, meta["shares"], 60)))
        polled = int(postal_registered * rng.uniform(0.83, 0.92))
        rejected = int(polled * rng.uniform(0.02, 0.04))
        postal_shares = list(meta["shares"])
        postal_shares[0] *= 1.15  # postal voters leaned towards the NPP in 2024
        postal_shares = [s / sum(postal_shares) for s in postal_shares]
        rows.append(dict(district=district, division=f"{district} Postal Votes", result_type="Postal Votes",
                         registered_voters=postal_registered, total_polled=polled, rejected_votes=rejected,
                         votes=_split_votes(np_rng, polled - rejected, postal_shares, 120)))

    df = pd.DataFrame(rows)
    df[VOTE_COLUMNS] = pd.DataFrame(df.pop("votes").tolist(), index=df.index)
    df["data_source"] = "synthetic_calibrated_fallback"
    return assign_release_order(df, rng)


RELEASE_ORDER_FILE = ROOT / "data" / "raw" / "release_order_2024.txt"
# spellings in the release list -> division names in the results file
DIVISION_ALIASES = {("Kandy", "Kandy"): "Mahanuwara"}


def _norm(text: str) -> str:
    return re.sub(r"[^a-z]", "", str(text).lower())


def assign_release_order(df: pd.DataFrame, rng: random.Random | None = None) -> pd.DataFrame:
    """Order the 182 rows by the real 2024 announcement sequence in data/raw/release_order_2024.txt.

    Each line is "District - Division" (or "District - Postal Votes"). Rows are matched on the
    district, then the division name: exact (case/punctuation-insensitive), then an alias, then
    the closest spelling (difflib, e.g. "Haputhale" -> "Haputale"). Lines with no matching row are
    skipped and any row the list does not name is placed immediately after, in its current order,
    so there are always exactly 182 rows numbered 1..182. Vote counts are never touched.
    """
    df = df.copy().reset_index(drop=True)
    keys = {i: (r.district, "Postal Votes" if r.result_type == "Postal Votes" else r.division) for i, r in df.iterrows()}
    order, unmatched_lines = [], []
    for line in RELEASE_ORDER_FILE.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        district, division = (part.strip() for part in line.split(" - ", 1))
        division = DIVISION_ALIASES.get((district, division), division)
        free = [i for i, k in keys.items() if _norm(k[0]) == _norm(district) and i not in order]
        hit = [i for i in free if _norm(keys[i][1]) == _norm(division)]
        if not hit:
            close = difflib.get_close_matches(_norm(division), [_norm(keys[i][1]) for i in free], n=1, cutoff=0.6)
            hit = [i for i in free if close and _norm(keys[i][1]) == close[0]]
        if hit:
            order.append(hit[0])
        else:
            unmatched_lines.append(line.strip())
    rest = [i for i in df.index if i not in order]
    if unmatched_lines or rest:
        print(f"release order: {len(unmatched_lines)} list entries without a row {unmatched_lines}; "
              f"{len(rest)} rows placed after them {[keys[i] for i in rest]}")
    df = df.loc[order + rest].reset_index(drop=True)
    df["release_order"] = range(1, len(df) + 1)
    return df


# --- Ingest mode ---------------------------------------------------------------------------
def ingest(source: Path) -> pd.DataFrame:
    df = pd.read_csv(source)
    df.columns = [c.strip().lower().replace(" ", "_") for c in df.columns]
    df = df.rename(columns={k: v for k, v in COLUMN_ALIASES.items() if k in df.columns})
    missing = [c for c in REQUIRED_SOURCE_COLUMNS if c not in df.columns]
    if missing:
        raise SystemExit(f"Source CSV is missing columns: {missing}")
    for col in ["registered_voters", "rejected_votes", *VOTE_COLUMNS]:
        df[col] = pd.to_numeric(df[col], errors="raise").astype(int)
    df["result_type"] = df["result_type"].map(
        lambda v: "Postal Votes" if "postal" in str(v).lower() else "Polling Division")
    if "total_polled" not in df.columns:
        df["total_polled"] = df[VOTE_COLUMNS].sum(axis=1) + df["rejected_votes"]
    df["data_source"] = ("adaderana.lk 2024 final results" if source.resolve() == REAL_SOURCE.resolve()
                         else f"ingested:{source.name}")
    df = assign_release_order(df)
    return df


# --- Finalise ------------------------------------------------------------------------------
def finalise(df: pd.DataFrame, seed: int = SEED) -> pd.DataFrame:
    rng = random.Random(seed + 1)
    df = df.copy()
    df["valid_votes"] = df[VOTE_COLUMNS].sum(axis=1)
    df["total_polled"] = df["valid_votes"] + df["rejected_votes"]
    df["turnout_pct"] = (100 * df["total_polled"] / df["registered_voters"]).round(2)
    df["district_total_results"] = df["district"].map(district_total_results)
    df["result_id"] = [f"PE2024-{r:03d}" for r in df["release_order"]]
    df["display_name"] = [
        f"{d} - Postal Votes" if t == "Postal Votes" else f"{v} Polling Division - {d} District"
        for v, d, t in zip(df["division"], df["district"], df["result_type"])]
    start = datetime(2024, 9, 21, 22, 30)
    minutes = sorted(rng.uniform(0, 17 * 60) for _ in range(len(df)))
    df["announced_at"] = [(start + timedelta(minutes=m)).strftime("%Y-%m-%d %H:%M") for m in minutes]
    if "synthetic_observer_note" not in df.columns:
        df["synthetic_observer_note"] = [observer_note(rng, v, d) for v, d in zip(df["division"], df["district"])]
    return df[OUTPUT_COLUMNS]


def validate(df: pd.DataFrame) -> None:
    assert len(df) == TOTAL_RESULTS, f"expected {TOTAL_RESULTS} results, got {len(df)}"
    assert df["district"].nunique() == TOTAL_DISTRICTS, "expected 22 districts"
    assert (df["result_type"] == "Postal Votes").sum() == TOTAL_DISTRICTS, "expected 22 postal results"
    assert df["release_order"].tolist() == list(range(1, TOTAL_RESULTS + 1))
    counts = df.groupby("district").size()
    expected = {d: district_total_results(d) for d in DISTRICTS}
    bad = {d: (int(counts.get(d, 0)), n) for d, n in expected.items() if counts.get(d, 0) != n}
    assert not bad, f"district result counts differ from the official structure: {bad}"
    assert (df[VOTE_COLUMNS] >= 0).all().all()


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--source", type=Path, default=REAL_SOURCE, help="results CSV to ingest (default: real 2024 results)")
    parser.add_argument("--synthetic", action="store_true", help="use the offline synthetic generator instead")
    parser.add_argument("--output", type=Path, default=OUTPUT)
    args = parser.parse_args(argv)

    df = generate_fallback() if args.synthetic else ingest(args.source)
    df = finalise(df)
    validate(df)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    df.to_csv(args.output, index=False)
    totals = df[VOTE_COLUMNS].sum()
    print(f"Wrote {len(df)} results across {df['district'].nunique()} districts -> {args.output}")
    print("National valid-vote shares: " + ", ".join(
        f"{c.replace('_votes', '')}={100 * v / totals.sum():.2f}%" for c, v in totals.items()))
    print("#1:", df.loc[0, "display_name"], "| #182:", df.loc[len(df) - 1, "display_name"])


if __name__ == "__main__":
    main()
