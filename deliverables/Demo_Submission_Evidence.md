# Demonstration and supporting evidence

**Recorded demo (≤ 5 min):** `<paste YouTube unlisted / OneDrive link>`  
*Offline one-take walkthrough with voice-over (local API-key gateway + mock Bedrock): `election_desk_demo_voiceover.mp4`. Re-record against AWS for the final submission so authenticated inference hits the deployed endpoint.*
**Repository:** https://github.com/RathnayakaRMYR268485K/keyracealert · **Technical note:** [Technical_Decision_Note.pdf](Technical_Decision_Note.pdf)

Replace each `<...>` with a link or a screenshot committed under `evidence/` (screenshots: PNG,
crop to the relevant panel, show account IDs partially masked).

## A. Model deployment and inference (50)

| Rubric item | Evidence | Where |
|---|---|---|
| Automated cloud ML pipeline (10) | Studio pipeline graph: TrainModel → EvaluateModel → CheckReleaseCriteria → RegisterCandidate, status *Succeeded* | `evidence/01_pipeline_success.png` |
| | Pipeline definition in code | [`ml_pipeline/pipeline_definition.py`](../ml_pipeline/pipeline_definition.py), [`scripts/run_sagemaker_pipeline.py`](../scripts/run_sagemaker_pipeline.py) |
| Evaluation gate + failure test (10) | Local failing run: `python ml_pipeline/local_eval_test.py --simulate-bad-model` → REJECT, exit 1 | [`evidence/local_eval_bad_model.log`](../evidence/local_eval_bad_model.log) |
| | Local passing run | [`evidence/local_eval_good_model.log`](../evidence/local_eval_good_model.log) |
| | CI job asserting the bad model is rejected (Python 3.12 + 3.14) | [CI run on main](https://github.com/RathnayakaRMYR268485K/keyracealert/actions/runs/50607467961) |
| | Cloud run with `--simulate-bad-model`: execution *Failed* at `RejectBelowThreshold`, no new package | `evidence/02_pipeline_gate_failed.png` |
| Registry, versioning, approval (10) | Model Registry list showing versions and statuses (Pending → Approved; rejected bad version) | `evidence/03_registry_versions.png` |
| | Approved version detail with ModelQuality metrics + approval note | `evidence/04_registry_approved.png` |
| Separate CI/CD deployment workflow (10) | Successful *Deploy approved model (CD)* run triggered by `repository_dispatch` | `<link to Actions run>` |
| | Workflow + IaC | [`.github/workflows/deploy_model.yml`](../.github/workflows/deploy_model.yml), [`infra/serving.yaml`](../infra/serving.yaml), [`infra/approval_trigger.yaml`](../infra/approval_trigger.yaml) |
| Authenticated inference + deployed model verification (7) | Smoke test JSON: 200 with key, 403 without, `modelVersion` = approved | `evidence/smoke_test_v1.json` |
| | Endpoint `InService` + EndpointConfig tag `ModelPackageArn` | `evidence/05_endpoint_inservice.png` |
| | Demo video 1:15-2:35 | video |
| Rollback strategy + verification (3) | Procedure: Technical note §5, [`scripts/rollback.py`](../scripts/rollback.py) | note |
| | *(optional)* `rollback.py plan` output with v2 deployed and v1 as target | `evidence/06_rollback_plan.txt` |

## B. Foundation model integration (40)

| Rubric item | Evidence | Where |
|---|---|---|
| Managed FM integration + relevance (10) | Demo 2:35-3:05; CloudWatch / Bedrock invocation metrics | video, `evidence/07_bedrock_invocations.png` |
| Output validation (8) | Pydantic schema + grounding checks; unit tests | [`backend/schemas.py`](../backend/schemas.py), [`backend/output_safety.py`](../backend/output_safety.py), [`tests/test_briefing.py`](../tests/test_briefing.py) |
| Sensitive data / PII (8) | Audit drawer raw vs masked (demo 2:35); unit tests on NIC/phone/e-mail | [`backend/pii.py`](../backend/pii.py), [`tests/test_pii.py`](../tests/test_pii.py) |
| Output safety + guardrails (8) | Guardrail definition; guardrail intervention in demo 3:05-3:55; Bedrock console guardrail test | [`infra/bedrock_guardrail.yaml`](../infra/bedrock_guardrail.yaml), `evidence/08_guardrail_trace.png` |
| Safe dependency failure handling (6) | Outage toggle in demo 3:55; throttling + circuit-breaker unit test | [`backend/briefing_service.py`](../backend/briefing_service.py), [`tests/test_briefing.py`](../tests/test_briefing.py) |

## C. Documentation and reproducibility (10)

| Rubric item | Evidence |
|---|---|
| Architecture diagram (3) | [README § Architecture](../README.md#architecture), [`docs/architecture.md`](../docs/architecture.md) |
| Repository, configuration, execution instructions (3) | [README](../README.md), [`.env.example`](../.env.example), [`infra/`](../infra) |
| Demo + evidence (4) | this file, [`DEMO_SCRIPT_5MIN.md`](DEMO_SCRIPT_5MIN.md) |

## Cleanup
`bash scripts/teardown.sh` output and an empty *SageMaker → Endpoints* page: `evidence/09_teardown.png`.
