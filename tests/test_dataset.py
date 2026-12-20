import pandas as pd

from backend import data_loader as dl
from backend.election_meta import DISTRICTS, VOTE_COLUMNS
from scripts.prepare_full_dataset import finalise, generate_fallback, validate


def test_fallback_has_182_results_22_districts():
    df = finalise(generate_fallback())
    validate(df)
    assert len(df) == 182
    assert df["district"].nunique() == 22
    assert (df["result_type"] == "Postal Votes").sum() == 22
    assert df.loc[0, "display_name"] == "Ratnapura - Postal Votes"
    assert df.loc[5, "division"] == "Haputale"


def test_committed_csv_matches_structure():
    df = pd.read_csv(dl.DATA_PATH)
    validate(df)
    assert set(df.columns) >= {"release_order", "synthetic_observer_note", *VOTE_COLUMNS}


def test_district_portal_counts_at_result_6():
    df = dl.load_sequence()
    badulla = dl.district_tally(df, 5, "Badulla")
    assert (badulla["reported"], badulla["total"]) == (1, 10)
    assert dl.district_tally(df, 181, "Colombo")["total"] == 16
    assert sum(len(m["divisions"]) for m in DISTRICTS.values()) == 160


def test_national_tally_is_cumulative():
    df = dl.load_sequence()
    nat = dl.national_tally(df, 181)
    assert nat["counted"] == 182
    assert nat["valid_votes"] == int(df["valid_votes"].sum())
