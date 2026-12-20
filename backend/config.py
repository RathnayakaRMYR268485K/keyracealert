"""Runtime settings, read from environment variables (optionally a local, git-ignored .env)."""

from __future__ import annotations

import os
import secrets
from dataclasses import dataclass
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]

try:
    from dotenv import load_dotenv
    load_dotenv(ROOT / ".env")
except ImportError:  # optional dependency
    pass


def _flag(name: str, default: bool = False) -> bool:
    value = os.getenv(name)
    return default if value is None else value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    aws_region: str
    # ML inference: local | apigw | sigv4
    ml_mode: str
    sagemaker_api_url: str
    sagemaker_api_key: str
    sagemaker_endpoint_name: str
    local_api_key: str
    local_port: int
    # Foundation model
    use_mock_bedrock: bool
    bedrock_model_id: str
    bedrock_region: str
    guardrail_id: str
    guardrail_version: str
    bedrock_timeout_s: float


def load_settings() -> Settings:
    return Settings(
        aws_region=os.getenv("AWS_REGION", "us-east-1"),
        ml_mode=os.getenv("ML_INFERENCE_MODE", "local").strip().lower(),
        sagemaker_api_url=os.getenv("SAGEMAKER_API_URL", ""),
        sagemaker_api_key=os.getenv("SAGEMAKER_API_KEY", ""),
        sagemaker_endpoint_name=os.getenv("SAGEMAKER_ENDPOINT_NAME", "election-desk-serving-endpoint"),
        # A fresh random key per process if none is configured: never a hard-coded secret.
        local_api_key=os.getenv("LOCAL_API_KEY") or secrets.token_urlsafe(24),
        local_port=int(os.getenv("LOCAL_INFERENCE_PORT", "8765")),
        use_mock_bedrock=_flag("USE_MOCK_BEDROCK", True),
        bedrock_model_id=os.getenv("BEDROCK_MODEL_ID", "global.anthropic.claude-haiku-4-5-20251001-v1:0"),
        bedrock_region=os.getenv("BEDROCK_REGION", os.getenv("AWS_REGION", "us-east-1")),
        guardrail_id=os.getenv("BEDROCK_GUARDRAIL_ID", ""),
        guardrail_version=os.getenv("BEDROCK_GUARDRAIL_VERSION", ""),
        bedrock_timeout_s=float(os.getenv("BEDROCK_TIMEOUT_SECONDS", "12")),
    )
