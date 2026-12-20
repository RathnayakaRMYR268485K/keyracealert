"""Verify the deployed model: authenticated call succeeds, unauthenticated call is rejected,
and the endpoint reports the expected (approved) model version.

    python scripts/smoke_test_endpoint.py --expect-version v1
Writes evidence/smoke_test_<version>.json.
"""

from __future__ import annotations

import argparse
import json
import sys
import time
import urllib.error
import urllib.request
from pathlib import Path

import boto3

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = {"features": {"turnout_pct": 78.4, "postal_vote_ratio": 0.045, "top2_margin_pct": 21.7,
                       "others_share_pct": 3.9, "rejected_pct": 1.8}}


def post(url: str, api_key: str | None) -> tuple[int, dict]:
    headers = {"Content-Type": "application/json"}
    if api_key:
        headers["x-api-key"] = api_key
    req = urllib.request.Request(url, data=json.dumps(SAMPLE).encode(), headers=headers, method="POST")
    try:
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.status, json.loads(r.read())
    except urllib.error.HTTPError as e:
        return e.code, json.loads(e.read() or b"{}")


def main() -> int:
    p = argparse.ArgumentParser()
    p.add_argument("--stack", default="election-desk-serving")
    p.add_argument("--expect-version", required=True)
    p.add_argument("--expect-package")
    a = p.parse_args()

    outputs = {o["OutputKey"]: o["OutputValue"] for o in
               boto3.client("cloudformation").describe_stacks(StackName=a.stack)["Stacks"][0]["Outputs"]}
    key = boto3.client("apigateway").get_api_key(apiKey=outputs["ApiKeyId"], includeValue=True)["value"]
    url = outputs["PredictUrl"]

    # serverless endpoints can cold-start; retry the authenticated call briefly
    for attempt in range(5):
        auth_status, auth_body = post(url, key)
        if auth_status == 200:
            break
        time.sleep(10)
    unauth_status, unauth_body = post(url, None)

    checks = {
        "authenticated_call_200": auth_status == 200,
        "unauthenticated_call_403": unauth_status == 403,
        "model_version_matches": auth_body.get("modelVersion") == a.expect_version,
        "package_matches": a.expect_package is None or auth_body.get("modelPackageArn") == a.expect_package,
    }
    result = {"predictUrl": url, "authenticated": {"status": auth_status, "body": auth_body},
              "unauthenticated": {"status": unauth_status, "body": unauth_body}, "checks": checks}
    print(json.dumps(result, indent=2))
    out = ROOT / "evidence" / f"smoke_test_{a.expect_version}.json"
    out.parent.mkdir(exist_ok=True)
    out.write_text(json.dumps(result, indent=2))
    if not all(checks.values()):
        print("SMOKE TEST FAILED:", [k for k, v in checks.items() if not v])
        return 1
    print("SMOKE TEST PASSED")
    return 0


if __name__ == "__main__":
    sys.exit(main())
