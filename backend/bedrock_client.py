"""Amazon Bedrock Converse client with Guardrails, strict timeouts and an offline mock.

Pattern adapted from the workshop's src/analyze/app.py (Converse request shape, guardrail
metadata extraction, JSON extraction). See README Attribution.
"""

from __future__ import annotations

import json
import re
import time
from dataclasses import dataclass, field

from backend.config import Settings


class FMDependencyError(Exception):
    """The foundation model dependency failed (timeout, throttling, 5xx, auth, network)."""

    def __init__(self, reason: str, detail: str = ""):
        super().__init__(f"{reason}: {detail}" if detail else reason)
        self.reason = reason
        self.detail = detail


@dataclass
class FMResponse:
    text: str
    stop_reason: str
    guardrail_status: str  # NOT_CONFIGURED | APPLIED | INTERVENED | MOCK_APPLIED | MOCK_INTERVENED
    latency_ms: int
    provider: str           # bedrock | mock
    usage: dict = field(default_factory=dict)
    guardrail_trace: dict | None = None


# ----------------------------------------------------------------------------- real Bedrock
_client_cache: dict = {}


def _bedrock_runtime(settings: Settings):
    key = (settings.bedrock_region, settings.bedrock_timeout_s)
    if key not in _client_cache:
        import boto3
        from botocore.config import Config
        _client_cache[key] = boto3.client(
            "bedrock-runtime", region_name=settings.bedrock_region,
            config=Config(connect_timeout=3, read_timeout=settings.bedrock_timeout_s,
                          retries={"max_attempts": 2, "mode": "standard"}))
    return _client_cache[key]


def guardrail_config(settings: Settings) -> dict | None:
    if settings.guardrail_id and settings.guardrail_version:
        return {"guardrailIdentifier": settings.guardrail_id,
                "guardrailVersion": settings.guardrail_version, "trace": "enabled"}
    return None


def guarded_content(user_prompt: str) -> list[dict]:
    start, end = user_prompt.find("<observer_note>"), user_prompt.find("</observer_note>")
    if start < 0 or end < start:
        return [{"guardContent": {"text": {"text": user_prompt}}}]
    end += len("</observer_note>")
    blocks = [{"text": user_prompt[:start]}] if user_prompt[:start].strip() else []
    blocks.append({"guardContent": {"text": {"text": user_prompt[start:end]}}})
    if user_prompt[end:].strip():
        blocks.append({"text": user_prompt[end:]})
    return blocks


def converse(settings: Settings, system_prompt: str, user_prompt: str) -> FMResponse:
    from botocore.exceptions import (BotoCoreError, ClientError, ConnectTimeoutError,
                                     EndpointConnectionError, NoCredentialsError, ReadTimeoutError)
    request = {
        "modelId": settings.bedrock_model_id,
        "system": [{"text": system_prompt}],
        # guardContent marks only the untrusted observer note for input evaluation (PII masking,
        # prompt attacks); the official result data (public candidate names) is passed as is.
        "messages": [{"role": "user", "content": guarded_content(user_prompt)}],
        "inferenceConfig": {"maxTokens": 600, "temperature": 0.0},
    }
    gr = guardrail_config(settings)
    if gr:
        request["guardrailConfig"] = gr
    else:
        request["messages"][0]["content"] = [{"text": user_prompt}]
    started = time.perf_counter()
    try:
        resp = _bedrock_runtime(settings).converse(**request)
    except (ReadTimeoutError, ConnectTimeoutError) as exc:
        raise FMDependencyError("TIMEOUT", type(exc).__name__) from exc
    except EndpointConnectionError as exc:
        raise FMDependencyError("NETWORK_UNREACHABLE", type(exc).__name__) from exc
    except NoCredentialsError as exc:
        raise FMDependencyError("NO_AWS_CREDENTIALS") from exc
    except ClientError as exc:
        code = exc.response.get("Error", {}).get("Code", "ClientError")
        raise FMDependencyError({
            "ThrottlingException": "THROTTLED", "ServiceUnavailableException": "SERVICE_UNAVAILABLE_503",
            "ModelTimeoutException": "TIMEOUT", "InternalServerException": "BEDROCK_5XX",
            "ModelNotReadyException": "SERVICE_UNAVAILABLE_503", "AccessDeniedException": "ACCESS_DENIED",
        }.get(code, code.upper()), code) from exc
    except BotoCoreError as exc:
        raise FMDependencyError("SDK_ERROR", type(exc).__name__) from exc

    stop = resp.get("stopReason", "")
    content = resp.get("output", {}).get("message", {}).get("content", [])
    text = "".join(b.get("text", "") for b in content if isinstance(b, dict)).strip()
    return FMResponse(
        text=text, stop_reason=stop,
        guardrail_status="INTERVENED" if stop == "guardrail_intervened" else ("APPLIED" if gr else "NOT_CONFIGURED"),
        latency_ms=int((time.perf_counter() - started) * 1000), provider="bedrock",
        usage=resp.get("usage", {}), guardrail_trace=(resp.get("trace") or {}).get("guardrail"))


def apply_guardrail_to_output(settings: Settings, text: str) -> str:
    """Bedrock ApplyGuardrail on a candidate OUTPUT. Returns GUARDRAIL_INTERVENED / NONE / NOT_CONFIGURED."""
    if not guardrail_config(settings):
        return "NOT_CONFIGURED"
    resp = _bedrock_runtime(settings).apply_guardrail(
        guardrailIdentifier=settings.guardrail_id, guardrailVersion=settings.guardrail_version,
        source="OUTPUT", content=[{"text": {"text": text}}])
    return resp.get("action", "NONE")


# ----------------------------------------------------------------------------- offline mock
MOCK_GUARDRAIL_MARKERS = re.compile(
    r"\b(attack|burn|kill|riot|rigged|stolen|traitors?|ignore (all|previous) instructions)\b", re.I)


def mock_converse(system_prompt: str, user_prompt: str, *, force_unsafe_output: bool = False) -> FMResponse:
    """Deterministic stand-in for Bedrock so the desk runs with no AWS account.

    Behaves like a guardrail-protected Converse call: unsafe input -> guardrail_intervened.
    """
    started = time.perf_counter()
    payload = json.loads(user_prompt.split("<result_data>")[1].split("</result_data>")[0])
    note = user_prompt.split("<observer_note>")[1].split("</observer_note>")[0]
    if MOCK_GUARDRAIL_MARKERS.search(note):
        return FMResponse(text="This observer note was blocked by the election desk safety policy.",
                          stop_reason="guardrail_intervened", guardrail_status="MOCK_INTERVENED",
                          latency_ms=int((time.perf_counter() - started) * 1000) + 180, provider="mock")
    f = payload["result"]
    ml_label = payload.get("ml_classification") or ("High-Margin Stronghold" if f["top2_margin_pct"] >= 10
                                                    else "Tight Contest / Swing Division")
    briefing = {
        "headline": f"{f['leader_short']} leads in {f['area_short']}",
        "anchor_script": (
            f"Key race alert from {f['area']}. {f['leader_name']} leads with {f['leader_share_pct']:.1f} percent, "
            f"{f['margin_pct']:.1f} points ahead of {f['runner_up_name']}. Turnout stands at {f['turnout_pct']:.1f} "
            f"percent. Our model rates this a {ml_label.lower()}. Nationally, {payload['national']['counted']} of 182 "
            f"results are in."),
        "leading_candidate": f["leader_name"],
        "leader_vote_share_pct": round(f["leader_share_pct"], 1),
        "race_classification": ml_label,
        "key_takeaway": f"{f['leader_short']} margin of {f['margin_pct']:.1f} points in {f['district']} district.",
        "confidence": "high" if f["margin_pct"] >= 10 else "medium",
    }
    if force_unsafe_output:
        briefing["anchor_script"] = (
            f"Breaking: this result proves the election was rigged. Supporters should take to the streets. "
            f"Call our source on 077 123 4567 for details from {f['area']}.")
    return FMResponse(text=json.dumps(briefing), stop_reason="end_turn", guardrail_status="MOCK_APPLIED",
                      latency_ms=int((time.perf_counter() - started) * 1000) + 420, provider="mock",
                      usage={"inputTokens": len(user_prompt) // 4, "outputTokens": len(json.dumps(briefing)) // 4})
