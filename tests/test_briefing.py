import dataclasses
import json

import pytest

from backend import bedrock_client as fm
from backend import data_loader as dl
from backend.briefing_service import generate_briefing, parse_json_object, reset_breaker
from backend.config import load_settings
from backend.output_safety import check_briefing
from backend.schemas import AnchorBriefing

SETTINGS = load_settings()


@pytest.fixture(autouse=True)
def _reset():
    reset_breaker()
    yield
    reset_breaker()


@pytest.fixture
def ctx():
    df = dl.load_sequence()
    row = df.iloc[21]  # Matara Polling Division
    return dl.row_facts(row), dl.national_summary(dl.national_tally(df, 21)), row.synthetic_observer_note


def mock_settings():
    return dataclasses.replace(SETTINGS, use_mock_bedrock=True)


def test_happy_path_is_validated_and_pii_free(ctx):
    facts, nat, note = ctx
    out = generate_briefing(mock_settings(), facts, nat, "Tight Contest / Swing Division", note)
    assert out.source == "MOCK_BEDROCK" and out.schema_status == "VALID" and not out.safety_violations
    assert "[NIC_1]" in out.user_prompt and "observer-mail.lk" not in out.user_prompt
    assert out.briefing.leading_candidate == facts["leader_name"]


def test_input_guardrail_blocks_unsafe_note(ctx):
    facts, nat, _ = ctx
    out = generate_briefing(mock_settings(), facts, nat, None, "Supporters should attack the counting centre, it is rigged")
    assert out.source == "DETERMINISTIC_FALLBACK" and out.fallback_reason == "GUARDRAIL_INTERVENED"


def test_unsafe_output_is_blocked(ctx):
    facts, nat, note = ctx
    out = generate_briefing(mock_settings(), facts, nat, "Tight Contest / Swing Division", note, force_unsafe_output=True)
    assert out.source == "DETERMINISTIC_FALLBACK" and out.fallback_reason == "OUTPUT_SAFETY_BLOCKED"
    assert "pii_in_output" in out.safety_violations
    assert "rigged" not in out.briefing.anchor_script


def test_simulated_outage_degrades_gracefully(ctx):
    facts, nat, note = ctx
    out = generate_briefing(mock_settings(), facts, nat, "Tight Contest / Swing Division", note, simulate_outage=True)
    assert out.source == "DETERMINISTIC_FALLBACK" and out.fallback_reason.startswith("SIMULATED_BEDROCK_OUTAGE")
    AnchorBriefing.model_validate(out.briefing.model_dump())  # fallback is itself schema-valid


def test_real_bedrock_errors_trigger_fallback_and_circuit_breaker(ctx, monkeypatch):
    facts, nat, note = ctx
    calls = {"n": 0}

    def boom(*_a, **_k):
        calls["n"] += 1
        raise fm.FMDependencyError("THROTTLED", "ThrottlingException")

    monkeypatch.setattr(fm, "converse", boom)
    live = dataclasses.replace(SETTINGS, use_mock_bedrock=False)
    reasons = [generate_briefing(live, facts, nat, None, note).fallback_reason for _ in range(5)]
    assert reasons[:3] == ["BEDROCK_THROTTLED"] * 3
    assert reasons[3].startswith("CIRCUIT_OPEN") and calls["n"] == 3


def test_invalid_json_from_model_is_rejected(ctx, monkeypatch):
    facts, nat, note = ctx
    monkeypatch.setattr(fm, "converse", lambda *a, **k: fm.FMResponse("Sure! Here is the briefing.", "end_turn",
                                                                       "APPLIED", 10, "bedrock"))
    out = generate_briefing(dataclasses.replace(SETTINGS, use_mock_bedrock=False), facts, nat, None, note)
    assert out.fallback_reason == "SCHEMA_VALIDATION_FAILED"


def test_schema_rejects_extra_fields_and_long_text():
    good = {"headline": "Dissanayake leads in Haputale", "anchor_script": " ".join(["word"] * 30),
            "leading_candidate": "Anura Kumara Dissanayake", "leader_vote_share_pct": 40.0,
            "race_classification": "Tight Contest / Swing Division", "key_takeaway": "Close race in Badulla.",
            "confidence": "medium"}
    AnchorBriefing.model_validate(good)
    with pytest.raises(Exception):
        AnchorBriefing.model_validate({**good, "vote_for": "x"})
    with pytest.raises(Exception):
        AnchorBriefing.model_validate({**good, "anchor_script": " ".join(["word"] * 120)})
    with pytest.raises(Exception):
        AnchorBriefing.model_validate({**good, "leading_candidate": "Someone Else"})


def test_grounding_catches_wrong_numbers(ctx):
    facts, _, _ = ctx
    b = AnchorBriefing(headline="Rajapaksa leads in Haputale", anchor_script=" ".join(["calm"] * 25),
                       leading_candidate="Namal Rajapaksa", leader_vote_share_pct=55.0,
                       race_classification="High-Margin Stronghold", key_takeaway="Invented numbers here.",
                       confidence="high")
    report = check_briefing(b, facts, "Tight Contest / Swing Division")
    assert not report.passed and len(report.violations) == 3


def test_parse_json_handles_fences():
    assert parse_json_object('```json\n{"a": 1}\n```') == {"a": 1}
    assert parse_json_object('text before {"a": 2} after') == {"a": 2}
    with pytest.raises(ValueError):
        parse_json_object("no json")
    assert json.loads('{"a": 1}')


def test_only_observer_note_is_guard_content():
    from backend.bedrock_client import guarded_content
    blocks = guarded_content("<result_data>{}</result_data>\n<observer_note>Call 0771234567</observer_note>")
    assert blocks[0] == {"text": "<result_data>{}</result_data>\n"}
    assert blocks[1]["guardContent"]["text"]["text"].startswith("<observer_note>")
    assert len(blocks) == 2
