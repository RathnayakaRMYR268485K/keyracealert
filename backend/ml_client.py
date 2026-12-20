"""Authenticated client for the race-classifier endpoint.

Modes (ML_INFERENCE_MODE):
  local  - local server with API-key auth (offline, mirrors API Gateway behaviour)
  apigw  - API Gateway REST API with x-api-key -> Lambda -> SageMaker Serverless endpoint
  sigv4  - direct sagemaker-runtime InvokeEndpoint signed with IAM SigV4 credentials
"""

from __future__ import annotations

import json
import time
import urllib.error
import urllib.request
from dataclasses import dataclass

from backend.config import Settings


@dataclass
class Prediction:
    label: str | None
    probability: float | None
    model_version: str | None
    latency_ms: int
    mode: str
    endpoint: str
    status: str                 # OK | ERROR
    http_status: int | None = None
    error: str | None = None


class MLClient:
    def __init__(self, settings: Settings, local_url: str | None = None):
        self.s = settings
        self.mode = settings.ml_mode
        self.local_url = local_url or f"http://127.0.0.1:{settings.local_port}/predict"

    # ---------------------------------------------------------------- helpers
    @property
    def url(self) -> str:
        return self.s.sagemaker_api_url if self.mode == "apigw" else self.local_url

    @property
    def api_key(self) -> str:
        return self.s.sagemaker_api_key if self.mode == "apigw" else self.s.local_api_key

    def describe_auth(self) -> dict:
        if self.mode == "sigv4":
            return {"mode": "IAM SigV4", "target": f"sagemaker-runtime/{self.s.sagemaker_endpoint_name}",
                    "credential": "AWS credential chain (not stored in repo)"}
        key = self.api_key
        return {"mode": "API key (x-api-key)" + (" - API Gateway" if self.mode == "apigw" else " - local gateway"),
                "target": self.url, "credential": f"{key[:4]}...{key[-4:]}" if key else "MISSING"}

    def _http(self, features: dict, api_key: str | None) -> tuple[int, dict]:
        headers = {"Content-Type": "application/json"}
        if api_key:
            headers["x-api-key"] = api_key
        req = urllib.request.Request(self.url, data=json.dumps({"features": features}).encode(),
                                     headers=headers, method="POST")
        try:
            with urllib.request.urlopen(req, timeout=30) as r:
                return r.status, json.loads(r.read())
        except urllib.error.HTTPError as e:
            try:
                return e.code, json.loads(e.read() or b"{}")
            except json.JSONDecodeError:
                return e.code, {}

    # ---------------------------------------------------------------- public
    def predict(self, features: dict) -> Prediction:
        started = time.perf_counter()
        try:
            if self.mode == "sigv4":
                import boto3
                rt = boto3.client("sagemaker-runtime", region_name=self.s.aws_region)
                resp = rt.invoke_endpoint(EndpointName=self.s.sagemaker_endpoint_name,
                                          ContentType="application/json", Body=json.dumps({"features": features}))
                body = json.loads(resp["Body"].read())
                pred = body["predictions"][0]
                return Prediction(pred["label"], pred["probability"], body.get("modelVersion"),
                                  int((time.perf_counter() - started) * 1000), "sigv4",
                                  self.s.sagemaker_endpoint_name, "OK", 200)
            code, body = self._http(features, self.api_key)
            if code != 200:
                return Prediction(None, None, None, int((time.perf_counter() - started) * 1000), self.mode,
                                  self.url, "ERROR", code, body.get("message") or body.get("error") or "HTTP error")
            return Prediction(body["label"], body["probability"], body.get("modelVersion"),
                              int((time.perf_counter() - started) * 1000), self.mode,
                              body.get("endpointName", self.url), "OK", 200)
        except Exception as exc:  # network, credentials, endpoint down
            return Prediction(None, None, None, int((time.perf_counter() - started) * 1000), self.mode,
                              self.url, "ERROR", None, f"{type(exc).__name__}: {exc}"[:200])

    def unauthenticated_probe(self, features: dict) -> dict:
        """Send the same request with NO credentials; a correctly secured endpoint returns 401/403."""
        if self.mode == "sigv4":
            url = (f"https://runtime.sagemaker.{self.s.aws_region}.amazonaws.com/endpoints/"
                   f"{self.s.sagemaker_endpoint_name}/invocations")
            req = urllib.request.Request(url, data=json.dumps({"features": features}).encode(),
                                         headers={"Content-Type": "application/json"}, method="POST")
            try:
                with urllib.request.urlopen(req, timeout=15) as r:
                    return {"status": r.status, "body": r.read().decode()[:200], "rejected": False}
            except urllib.error.HTTPError as e:
                return {"status": e.code, "body": e.read().decode()[:200], "rejected": e.code in (401, 403)}
            except Exception as exc:
                return {"status": None, "body": str(exc)[:200], "rejected": False}
        code, body = self._http(features, None)
        return {"status": code, "body": body, "rejected": code in (401, 403)}
