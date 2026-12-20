"""Pydantic contract for the foundation-model output ("CNN Live Anchor Briefing")."""

from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from backend.election_meta import CANDIDATES

Candidate = Literal["Anura Kumara Dissanayake", "Sajith Premadasa", "Ranil Wickremesinghe",
                    "Namal Rajapaksa", "Others"]
RaceClass = Literal["High-Margin Stronghold", "Tight Contest / Swing Division"]


def _max_words(value: str, limit: int, name: str) -> str:
    if len(value.split()) > limit:
        raise ValueError(f"{name} must be at most {limit} words")
    return value.strip()


class AnchorBriefing(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    headline: str = Field(min_length=5, max_length=90)
    anchor_script: str = Field(min_length=20, max_length=600)
    leading_candidate: Candidate
    leader_vote_share_pct: float = Field(ge=0, le=100)
    race_classification: RaceClass
    key_takeaway: str = Field(min_length=5, max_length=200)
    confidence: Literal["low", "medium", "high"]

    @field_validator("headline")
    @classmethod
    def _headline_words(cls, v: str) -> str:
        return _max_words(v, 14, "headline")

    @field_validator("anchor_script")
    @classmethod
    def _script_words(cls, v: str) -> str:
        return _max_words(v, 80, "anchor_script")

    @field_validator("key_takeaway")
    @classmethod
    def _takeaway_words(cls, v: str) -> str:
        return _max_words(v, 25, "key_takeaway")


assert set(CANDIDATES.values()) == set(Candidate.__args__)  # keep schema and metadata in sync

BRIEFING_JSON_SCHEMA = AnchorBriefing.model_json_schema()
