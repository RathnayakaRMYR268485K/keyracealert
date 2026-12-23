# Technical Decision Note - Election Desk AI Assistant (AWS)

**Use case.** A TV results desk receives 182 results (160 polling divisions + 22 postal; real 2024 counts from Ada Derana) on election night. A SageMaker-hosted classifier labels each result *High-Margin Stronghold* or *Tight Contest / Swing Division*; Amazon Bedrock (Claude Haiku 4.5) writes a validated JSON anchor briefing.

## 1. Architecture and implementation decisions
- **SageMaker Pipelines with the AWS-managed scikit-learn container** (Train → Evaluate → Condition → Register/Fail): no custom image to build or patch; the raw JSON pipeline is version-controlled and unit-tested offline. New AWS accounts have a 0 quota for CPU training instances, so `--train-on processing` runs the same `train.py` in an `ml.t3.medium` Processing job with an identical `model.tar.gz` (used for the reference run in `ap-south-1`).
- **Serverless inference** (2 GB, max concurrency 2): pay per request, no idle cost for a one-night workload; cold starts are acceptable and covered by smoke-test retries.
- **Authenticated inference**: API Gateway REST API with **API key + usage plan** (throttle 5 rps, 5k/day) → Lambda proxy (input validation, invoke-only IAM on one endpoint) → endpoint. Direct **IAM SigV4** to `sagemaker-runtime` is supported as a second mode. Secrets live in `.env` (git-ignored) or AWS; GitHub uses **OIDC** (trust pinned to `main`, both classic and ID-based subject formats), no stored AWS keys.
- **Separate CD**: `deploy_model.yml` only deploys a package already *Approved*; it is triggered by EventBridge (approval event) → Lambda → `repository_dispatch`, or manually. The GitHub role can only touch the serving stack; CloudFormation runs with its own execution role.

## 2. Model registration and release criteria
- **Gate (in the pipeline and in `local_eval_test.py`):** macro-F1 ≥ **0.80** *and* Tight-Contest recall ≥ **0.70** on a stratified held-out set. Macro-F1 weights both classes equally (avoids a model that just predicts the majority "stronghold" class); swing recall is added because missing a tight race is the costly error (the desk would under-cover a contested seat).
- Fail → `RejectBelowThreshold` FailStep: nothing is registered. `--simulate-bad-model` trains a random classifier (macro-F1 ≈ 0.53) and is rejected locally (exit 1, asserted in CI) and in the cloud (`SimulateBadModel=true`).
- Pass → registered as **PendingManualApproval** with `evaluation.json` attached as ModelQuality metrics and the release label as metadata. A human reviews and approves; only then does CD run.
- CD verifies `Approved` status, deploys the exact package ARN, waits for `InService`, then the smoke test asserts: authenticated call = 200, call without key = 403, and the returned `modelVersion` equals the approved release.

## 3. Foundation model safety controls
- **PII before the FM:** regex masking of Sri Lankan NIC (old `#########V/X`, new 12-digit), mobile/landline (`07X`, `+94`), e-mail, vehicle plates and honorific + names → typed placeholders (`[NIC_1]`). The mapping never leaves app memory. The note is wrapped as untrusted input; the system prompt forbids following instructions inside it.
- **Bedrock Guardrail:** content filters (hate, insults, violence, misconduct, prompt attack), denied topics (violence incitement, unverified fraud claims, partisan endorsement), profanity list, PII anonymisation incl. an NIC regex. Only the untrusted observer note is sent as `guardContent`, so names are masked there while public candidate names in the official data stay intact; the output is assessed in full.
- **Output validation:** strict Pydantic `AnchorBriefing` (no extra fields, enums, word limits) → local output filter (PII re-scan, fraud/incitement/endorsement patterns) → **grounding checks** (leader and vote share ±1 pp must match the data; classification must equal the deployed ML label). Any failure = the text is discarded.

## 4. Dependency failure handling
Converse uses 3 s connect / 12 s read timeouts and 2 standard retries. Timeouts, throttling, 5xx, access/credential errors, guardrail interventions and invalid JSON are mapped to explicit reasons; a **circuit breaker** stops calling Bedrock for 60 s after 3 consecutive failures. In every case the desk shows a **deterministic, schema-valid summary** built from the official numbers and the ML label, flagged "GRACEFUL DEGRADATION". If the ML endpoint fails, a transparent rule (margin ≥ 10 pts) is shown and labelled as such.

## 5. Model rollback and verification
1. `python scripts/rollback.py plan` - reads the deployed ARN from the serving stack and selects the newest *earlier Approved* version in the package group.
2. Mark the faulty version **Rejected** (`rollback.py execute --reject-current`) so it cannot be redeployed.
3. Redeploy the target through the same CD path (`gh workflow run deploy_model.yml -f model_package_arn=<previous ARN>`); CloudFormation creates a new endpoint config and SageMaker swaps traffic without deleting the endpoint.
4. **Verify:** `aws sagemaker describe-endpoint` shows the new EndpointConfig `InService`; the smoke test asserts the endpoint now returns the previous `modelVersion` and the stack output `DeployedModelPackageArn` equals the target; check CloudWatch `Invocation5XXErrors` = 0. If CloudFormation itself fails, it rolls the stack back automatically to the last good configuration. **Verified on AWS:** v3 deployed, then CD redeployed v2 and the smoke test confirmed `modelVersion` v2 (GitHub run 51309769760).
