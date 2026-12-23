# AWS run evidence (23 Dec 2026, Region ap-south-1)

Account on the AWS free plan; every step below ran in `ap-south-1` (Mumbai), the only Region the
account's service control policy allows. Times are UTC.

| # | Requirement | What happened | Evidence |
|---|---|---|---|
| 1 | Infrastructure as code | `election-desk-bootstrap`, `election-desk-github-oidc`, `election-desk-guardrail` stacks created | CloudFormation console |
| 2 | Pipeline: train, evaluate, gate | Good candidate passed (macro-F1 0.943, swing recall 0.934) and was registered as *PendingManualApproval* | `aws_pipeline_v1_good.log` |
| 3 | Gate rejects a bad model | `--simulate-bad-model` run stopped at `RejectBelowThreshold`; nothing registered | `aws_pipeline_v1_bad_rejected.log` |
| 4 | Human approval in Model Registry | v2 and v3 Approved with reviewer notes; v1 Rejected (its container env could not load the inference code on serverless) | `aws_model_registry.txt` |
| 5 | Separate CD workflow, OIDC, no stored keys | GitHub Actions *Deploy approved model (CD)* run [51307408678](https://github.com/RathnayakaRMYR268485K/keyracealert/actions/runs/51307408678) deployed package /2 | Actions run log |
| 6 | Authenticated inference | API key call 200 (v2, "High-Margin Stronghold"); call without key 403 | `aws_cd_run_51307408678_smoke.txt`, `screenshots/03_unauthenticated_403.jpg` |
| 7 | Rollback | v3 deployed (`smoke_test_v3.json`), rollback plan v3 -> v2 (`aws_rollback_plan.txt`), then CD run [51309769760](https://github.com/RathnayakaRMYR268485K/keyracealert/actions/runs/51309769760) redeployed /2 and the smoke test confirmed v2 | both files + Actions run |
| 8 | Bedrock + Guardrails + PII + schema | Live Claude Haiku 4.5 (`global.` profile) briefing with guardrail `u4ghni44qhu7` v3: SOURCE BEDROCK, PII MASKED, SCHEMA VALID, GUARDRAIL APPLIED, OUTPUT CHECKS PASS | `screenshots/02_aws_inference_and_bedrock_briefing.jpg` |
| 9 | Unsafe input blocked | Inciting note with fake NIC/phone: PII masked, guardrail INTERVENED, audience sees the data-only summary | `screenshots/04_guardrail_blocks_unsafe_note.jpg` |
| 10 | Outage fallback | Simulated Bedrock 503/timeout -> deterministic fallback | app sidebar toggle "Simulate Bedrock API Outage" |

## Problems found on a real new account, and the fixes (all in git history)

- Region SCP: regional services only in `ap-south-1`, so every command runs with `AWS_REGION=ap-south-1`.
- Training quota 0 for CPU instances, GPU stuck "waiting for capacity": `--train-on processing` runs the same `train.py` in an `ml.t3.medium` Processing job.
- SageMaker role lacked `CreateModelPackageGroup`; registry metadata cannot contain `<` or `>`.
- GitHub OIDC subject for a new repo carries immutable IDs (`repo:Owner@id/repo@id:ref:refs/heads/main`); the deploy role trusts both forms.
- Serverless containers run as non-root, so the code dir is put on `PYTHONPATH`.
- `!Ref` on an endpoint returns its ARN; the proxy Lambda now gets `EndpointName`.
- A failed first deploy leaves `ROLLBACK_COMPLETE`; the deploy script now recreates the stack.
- Bedrock: Anthropic use-case form needed once; the guardrail masked candidate names and flagged neutral reporting as endorsement, so only the observer note is sent as `guardContent`, the NAME filter is input-only, and the endorsement topic is reworded (guardrail version 3).
