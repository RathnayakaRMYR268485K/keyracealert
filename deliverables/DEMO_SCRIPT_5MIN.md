# 4.5-minute demonstration script (limit: 5:00)

> **After teardown (23 Dec 2026):** the AWS resources from the reference run were deleted to stop
> cost. Record the app in **offline mode** (default `.env`), and for each cloud step show the AWS
> evidence instead: `evidence/screenshots/02-04` (desk against AWS: authenticated 200, 403, live
> Bedrock briefing, guardrail block), GitHub runs
> [51307408678](https://github.com/RathnayakaRMYR268485K/keyracealert/actions/runs/51307408678) (CD +
> smoke test) and [51309769760](https://github.com/RathnayakaRMYR268485K/keyracealert/actions/runs/51309769760)
> (rollback v3 → v2), and `evidence/AWS_RUN_EVIDENCE.md`. To demo live again, rerun the README
> runbook (about 40 minutes).

**Before recording (not on camera)**

- Serving stack deployed by `deploy_model.yml` from an **Approved** package; `.env` set to
  `ML_INFERENCE_MODE=apigw`, `SAGEMAKER_API_URL`, `SAGEMAKER_API_KEY`, `USE_MOCK_BEDROCK=false`,
  `BEDROCK_GUARDRAIL_ID/VERSION` (see README §AWS runbook).
- Warm the serverless endpoint once: `python scripts/smoke_test_endpoint.py --expect-version v1`.
- `streamlit run app.py`, browser at 100 % zoom, sidebar open, "Seconds per result" = 2.
- Second tab: AWS console → SageMaker Studio → Model Registry → `election-desk-race-classifier`.
- Third tab: GitHub → Actions → latest successful *Deploy approved model (CD)* run.
- Pre-render the preview clip once (sidebar → Preview → Generate) so the download is instant.

| Time | On screen | Click / action | Narration (say) |
|---|---|---|---|
| 0:00-0:20 | Desk at result #1 | none | "This is an election-night desk for the 2024 Sri Lankan Presidential Election: 182 results, 22 districts. Each arrival calls a SageMaker model and a Bedrock foundation model." |
| 0:20-0:55 | Model Registry tab | Show version list: v1 **Approved**, bad candidate absent; open v1 → *Model quality* metrics | "The SageMaker Pipeline trains, evaluates, and only registers a model when macro-F1 is at least 0.80 and swing recall at least 0.70. It lands as PendingManualApproval; I approved v1 after reviewing these metrics." |
| 0:55-1:15 | GitHub Actions tab | Open the CD run → *Summary* | "Approval fired an EventBridge event that triggered this separate deployment workflow. It deployed exactly that package and its smoke test checked the API key, a 403 without it, and the model version." |
| 1:15-1:50 | Desk | **Next Result Arrival** once, then sidebar → **Jump to Result #** → `#22 · Matara Polling Division ...` | "Here is a Key Race Alert for Matara, the second polling division announced on the night. Anura Kumara Dissanayake leads by 27,005 votes, the national counter is at 22 of 182, and the Matara District Portal is at 2 of 8." |
| 1:50-2:20 | AI layer, ML card | Point at label, `modelVersion`, latency, *AUTHENTICATED 200* badge, auth box in sidebar | "The classifier, served from the approved endpoint through API Gateway with an API key, rates this a High-Margin Stronghold: a 37-point lead. (For the other class, #26 Badulla is a Tight Contest.) The model version matches the approved release." |
| 2:20-2:35 | Sidebar | **Test unauthenticated request** | "The same call without a key is rejected with 403 Forbidden." |
| 2:35-3:05 | Briefing card + **PII & Schema Audit Drawer** | Scroll to drawer | "Bedrock wrote this anchor briefing. On the left, the raw observer note with a fabricated NIC and phone number; on the right, the masked prompt that was actually sent. The JSON passed Pydantic validation and the grounding checks against the official numbers." |
| 3:05-3:35 | Test console | **Send unsafe observer note** | "An inciting note claiming the result is rigged: the Bedrock Guardrail intervenes, nothing unsafe reaches the screen, and the desk shows a data-only summary." |
| 3:35-3:55 | Test console | **Unsafe model output** | "If the model itself produced unsafe text with a phone number, the output guardrail and our local filter block it." |
| 3:55-4:15 | Sidebar | Tick **Simulate Bedrock API Outage**, click **Next Result Arrival** | "Now Bedrock is down. The desk keeps running: a deterministic summary, clearly flagged, and the ML prediction still works." Untick afterwards. |
| 4:15-4:30 | Sidebar | Toggle **Auto-Play** for 3 results, then **Download MP4** | "Auto-play streams the night, and the generator exports the whole sequence as a broadcast video." |
| 4:30 | | stop | "Rollback, the failed-gate test and teardown evidence are linked in the submission." |

**If something fails live:** switch `.env` back to the offline defaults (local API-key gateway + mock
Bedrock); every control above still works, and the badges say "local gateway" / "MOCK".
