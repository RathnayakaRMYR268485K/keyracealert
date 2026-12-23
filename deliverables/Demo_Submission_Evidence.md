# Demonstration and supporting evidence

**Student:** Yasitha Ramith · MSc in Data Science and AI, University of Moratuwa  
**Repository:** https://github.com/RathnayakaRMYR268485K/keyracealert · **Technical note:** [Technical_Decision_Note.pdf](Technical_Decision_Note.pdf) · **Demo script:** [DEMO_SCRIPT_5MIN.md](DEMO_SCRIPT_5MIN.md)  
**Recorded demo (4:43, voice-over):** `election_desk_final_demo_aws_evidence.mp4` · upload link: `<paste YouTube unlisted / OneDrive link>`. Segment map: 0:00 intro · 0:40 architecture (C1) · 1:08 pipeline + gate (A1, A2) · 1:37 registry (A3) · 1:54 CD + smoke test (A4, A5) · 2:22 desk on AWS (B1, B2) · 2:50 PII + 403 (B3, A5) · 3:12 guardrail (B4) · 3:30 rollback (A6) · 3:50 outage fallback, offline recording (B5) · 4:11 docs + teardown (C2, C3)

**Cloud run:** AWS account on the free plan, Region `ap-south-1` (Mumbai), 23 December 2026. Every
step below ran on AWS. All resources were then deleted with `scripts/teardown.sh`. The full log of
the run, including the problems hit on a new account and their fixes, is in
[`evidence/AWS_RUN_EVIDENCE.md`](../evidence/AWS_RUN_EVIDENCE.md).

## A. Model deployment and inference (50)

| Rubric item | Evidence | Where |
|---|---|---|
| Automated cloud ML pipeline (10) | SageMaker Pipeline `election-desk-race-classifier`: TrainModel → EvaluateModel → CheckReleaseCriteria → RegisterCandidate, execution *Succeeded* | [`evidence/aws_pipeline_v1_good.log`](../evidence/aws_pipeline_v1_good.log) |
| | Pipeline definition in code, unit-tested | [`ml_pipeline/pipeline_definition.py`](../ml_pipeline/pipeline_definition.py), [`scripts/run_sagemaker_pipeline.py`](../scripts/run_sagemaker_pipeline.py), [`tests/test_ml.py`](../tests/test_ml.py) |
| Evaluation gate + failure test (10) | Gate: macro-F1 ≥ 0.80 and swing recall ≥ 0.70. Good model: macro-F1 0.943, swing recall 0.934, registered | [`evidence/aws_pipeline_v1_good.log`](../evidence/aws_pipeline_v1_good.log) |
| | Cloud failure test: `--simulate-bad-model` run stopped at `RejectBelowThreshold`, nothing registered | [`evidence/aws_pipeline_v1_bad_rejected.log`](../evidence/aws_pipeline_v1_bad_rejected.log) |
| | Local and CI failure test (exit 1 asserted on Python 3.12 + 3.14) | [`evidence/local_eval_bad_model.log`](../evidence/local_eval_bad_model.log), [CI run](https://github.com/RathnayakaRMYR268485K/keyracealert/actions/runs/50607467961) |
| Registry, versioning, approval (10) | Model Registry group with 3 versions: v1 Rejected (with reason), v2 and v3 Approved with reviewer notes; metrics attached as ModelQuality | [`evidence/aws_model_registry.txt`](../evidence/aws_model_registry.txt), [`scripts/approve_model.py`](../scripts/approve_model.py) |
| Separate CI/CD deployment workflow (10) | GitHub Actions *Deploy approved model (CD)*, OIDC login, no stored AWS keys; deployed approved package `/2` | [Run 51307408678](https://github.com/RathnayakaRMYR268485K/keyracealert/actions/runs/51307408678), [`.github/workflows/deploy_model.yml`](../.github/workflows/deploy_model.yml), [`infra/serving.yaml`](../infra/serving.yaml) |
| Authenticated inference + deployed model verification (7) | Smoke test: API key → 200 (`High-Margin Stronghold`, `modelVersion` v2, package ARN matches); no key → 403 | [`evidence/aws_cd_run_51307408678_smoke.txt`](../evidence/aws_cd_run_51307408678_smoke.txt) |
| | Desk calling the AWS endpoint through API Gateway (AUTHENTICATED 200, model v2) and the 403 test | [`screenshots/02`](../evidence/screenshots/02_aws_inference_and_bedrock_briefing.jpg), [`screenshots/03`](../evidence/screenshots/03_unauthenticated_403.jpg) |
| Rollback strategy + verification (3) | v3 approved and deployed ([`smoke_test_v3.json`](../evidence/smoke_test_v3.json)); `rollback.py plan` chose v2 ([`aws_rollback_plan.txt`](../evidence/aws_rollback_plan.txt)); CD redeployed v2 and the smoke test confirmed `modelVersion` v2 | [Run 51309769760](https://github.com/RathnayakaRMYR268485K/keyracealert/actions/runs/51309769760), Technical note §5 |

## B. Foundation model integration (40)

| Rubric item | Evidence | Where |
|---|---|---|
| Managed FM integration + relevance (10) | Live Amazon Bedrock (Claude Haiku 4.5, `global.` profile) writes the anchor briefing for result #22 Matara: badge SOURCE: BEDROCK | [`screenshots/02`](../evidence/screenshots/02_aws_inference_and_bedrock_briefing.jpg), [`backend/bedrock_client.py`](../backend/bedrock_client.py) |
| Output validation (8) | Pydantic `AnchorBriefing` (SCHEMA: VALID) + grounding checks (leader, share ±1 pp, ML label) → OUTPUT CHECKS: PASS | [`backend/schemas.py`](../backend/schemas.py), [`backend/output_safety.py`](../backend/output_safety.py), [`tests/test_briefing.py`](../tests/test_briefing.py) |
| Sensitive data / PII (8) | Audit drawer: raw observer note vs masked prompt (NAME, NIC, PHONE, EMAIL → placeholders) before Bedrock; guardrail anonymises PII in the note | [`screenshots/02`](../evidence/screenshots/02_aws_inference_and_bedrock_briefing.jpg), [`backend/pii.py`](../backend/pii.py), [`tests/test_pii.py`](../tests/test_pii.py) |
| Output safety + guardrails (8) | Bedrock Guardrail (content filters, prompt attack, denied topics, PII, NIC regex). Inciting note with prompt injection → GUARDRAIL: INTERVENED, audience sees the data-only summary | [`screenshots/04`](../evidence/screenshots/04_guardrail_blocks_unsafe_note.jpg), [`infra/bedrock_guardrail.yaml`](../infra/bedrock_guardrail.yaml) |
| Safe dependency failure handling (6) | Timeouts, retries, error mapping, circuit breaker; outage toggle gives a schema-valid deterministic summary | [`backend/briefing_service.py`](../backend/briefing_service.py), [`tests/test_briefing.py`](../tests/test_briefing.py), demo video |

## C. Documentation and reproducibility (10)

| Rubric item | Evidence |
|---|---|
| Architecture diagram (3) | [README § Architecture](../README.md#architecture), [`docs/architecture.md`](../docs/architecture.md) |
| Repository, configuration, execution instructions (3) | [README](../README.md) (local, offline, AWS runbook incl. new-account notes), [`.env.example`](../.env.example), [`infra/`](../infra) |
| Demo + evidence (4) | this file, [`evidence/AWS_RUN_EVIDENCE.md`](../evidence/AWS_RUN_EVIDENCE.md), [`DEMO_SCRIPT_5MIN.md`](DEMO_SCRIPT_5MIN.md), recorded demo |

## Cleanup
After the evidence was captured, `AWS_REGION=ap-south-1 bash scripts/teardown.sh` deleted the
serving, guardrail, OIDC and bootstrap stacks, the pipeline, all model packages and the S3 bucket.
A check afterwards found no stacks, endpoints, models, running jobs, buckets, Lambda functions,
APIs or guardrails left in the account; CloudWatch log groups and experiment records were also
removed. The IAM access key used for the run is deleted by the account owner.
