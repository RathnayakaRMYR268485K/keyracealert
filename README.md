# Election Desk AI Assistant · 2024 Sri Lankan Presidential Election

CNN-style election-night desk for all **22 districts** and **182 results** (160 polling divisions +
22 postal results), with a **SageMaker-deployed ML model** and a **guarded Amazon Bedrock
foundation model**. Built for the *Applied AI Deployment* continuous assessment
(MSc in Data Science and AI, University of Moratuwa) on **AWS**.

![Election desk](docs/images/desk.jpg)

## LMS submission map

| LMS portal | Submit | Contents |
|---|---|---|
| **1 · Source Code Repository** | link to this repository | code, pipeline + CI/CD config, IaC, real 2024 results + synthetic test data, architecture diagram, setup guide, attribution, evidence links |
| **2 · Technical Note** | [`deliverables/Technical_Decision_Note.pdf`](deliverables/Technical_Decision_Note.pdf) (1 page) | source: [`Technical_Decision_Note.md`](deliverables/Technical_Decision_Note.md), rebuild with `python deliverables/export_technical_note_pdf.py` |
| **3 · Demonstration** | video link + [`deliverables/Demo_Submission_Evidence.md`](deliverables/Demo_Submission_Evidence.md) | recording script: [`deliverables/DEMO_SCRIPT_5MIN.md`](deliverables/DEMO_SCRIPT_5MIN.md) |

The one-paragraph proposal is in [`deliverables/Proposal.md`](deliverables/Proposal.md).

## What it does

On every result arrival (button, *Jump to Result #*, or *Auto-Play*):

1. **Key Race Alert** for the division in CNN style: the Top-4 (`akd`, `sajith`, `ranil`, `namal`) + *Others*
   ranked as white rows with vote count, lead ("X AHEAD") and a coloured % box (AKD red, Sajith yellow,
   Ranil orange, Namal pink, Others ash grey) on a grey board.
2. **National counter** `X / 182 Results Reported` with cumulative totals and percentages.
3. **District Portal** for the result's district (`2 / 8` Matara, `3 / 16` Colombo...), plus a grid
   and selector for all 22 portals.
4. **AI layer**
   - **SageMaker race classifier** (authenticated request): *High-Margin Stronghold* vs
     *Tight Contest / Swing Division* from turnout %, postal-vote ratio, top-2 margin, minor-candidate
     share and rejected-vote %.
   - **Bedrock anchor briefing**: observer note → PII masking → Claude (Converse + Guardrail) →
     Pydantic validation → output safety + grounding → *Yasitha Ramith Anchor Briefing*.

Demo controls in the sidebar: authentication status and a 401/403 probe, PII & schema audit
drawer, guardrail trigger tests (unsafe input and unsafe output), *Simulate Bedrock API Outage*,
and an MP4 broadcast generator (15-result preview or the full 182).

![AI layer and audit drawer](docs/images/ai_layer.jpg)

## Architecture

```mermaid
flowchart LR
  subgraph DEV["Developer / Instructor"]
    LOCAL["local_eval_test.py<br/>F1 gate (good + --simulate-bad-model)"]
    RUN["run_sagemaker_pipeline.py"]
    APPROVE["Model Registry approval<br/>(Studio or approve_model.py)"]
  end

  subgraph AWS["AWS account (us-east-1)"]
    S3[("S3 artifact bucket<br/>code · train/test CSV · model.tar.gz · evaluation.json")]
    subgraph PIPE["SageMaker Pipeline: election-desk-race-classifier"]
      TRAIN["TrainModel<br/>sklearn container"] --> EVAL["EvaluateModel<br/>macro-F1 · swing recall"]
      EVAL --> GATE{"CheckReleaseCriteria<br/>F1 ≥ 0.80 AND recall ≥ 0.70"}
      GATE -- pass --> REG["RegisterCandidate<br/>PendingManualApproval"]
      GATE -- fail --> FAIL["RejectBelowThreshold<br/>(FailStep)"]
    end
    REGISTRY[("SageMaker Model Registry<br/>versioned packages")]
    EB["EventBridge rule<br/>status = Approved"] --> DISPATCH["Lambda<br/>repository_dispatch"]
    subgraph SERVE["Serving stack (CloudFormation)"]
      APIGW["API Gateway<br/>x-api-key + usage plan"] --> PROXY["Lambda proxy<br/>input validation"]
      PROXY --> EP["SageMaker Serverless endpoint<br/>approved package only"]
    end
    BR["Amazon Bedrock<br/>Claude Haiku 4.5 (Converse)"]
    GR["Bedrock Guardrail<br/>content · denied topics · PII/NIC regex"]
    SM_SECRET[("Secrets Manager<br/>GitHub dispatch token")]
  end

  subgraph GH["GitHub"]
    CI["ci.yml<br/>pytest + local gate tests"]
    CD["deploy_model.yml<br/>OIDC → CloudFormation → smoke test"]
  end

  subgraph APP["Streamlit Election Desk (app.py)"]
    UI["CNN-style desk<br/>182 results · 22 District Portals"]
    MLC["ml_client<br/>authenticated inference"]
    PII["pii.py<br/>Sri Lankan PII masking"]
    BS["briefing_service<br/>Pydantic · output safety · fallback"]
  end

  RUN --> S3 --> TRAIN
  REG --> REGISTRY
  APPROVE --> REGISTRY --> EB
  DISPATCH -.token.-> SM_SECRET
  DISPATCH --> CD
  CD -->|deploy approved ARN| SERVE
  UI --> MLC -->|HTTPS + API key| APIGW
  UI --> PII --> BS -->|masked prompt| BR
  BR <--> GR
  BS -->|validated briefing or deterministic fallback| UI
```

More detail: [`docs/architecture.md`](docs/architecture.md).

## Repository layout

```
app.py                         Streamlit election desk (CNN style)
backend/
  election_meta.py             22 districts, 160 division names, candidates, colours
  data_loader.py               182-result sequence, national + district tallies, ML features
  ml_client.py                 authenticated inference: API key (API Gateway), IAM SigV4, local
  local_inference_server.py    offline stand-in for API Gateway + endpoint (enforces x-api-key)
  pii.py                       Sri Lankan PII masking (NIC, phone, e-mail, plates, names)
  schemas.py                   Pydantic AnchorBriefing contract
  bedrock_client.py            Bedrock Converse + Guardrail, timeouts, error mapping, offline mock
  output_safety.py             PII re-scan, unsafe-content filter, grounding checks
  briefing_service.py          orchestration, circuit breaker, deterministic fallback
  config.py                    settings from environment / .env
ml_pipeline/
  code/train.py evaluate.py inference.py common.py   run unchanged in the SageMaker sklearn container
  pipeline_definition.py       Train → Evaluate → Gate → Register(PendingManualApproval) | Fail
  generate_training_data.py    synthetic historical training/test set
  local_eval_test.py           local gate test (--simulate-bad-model)
scripts/
  prepare_full_dataset.py      ingest official CSV or generate all 182 results + fake-PII notes
  run_sagemaker_pipeline.py    upload, upsert and start the pipeline
  approve_model.py             list / approve / reject registry versions
  deploy_approved.sh           used by CD: verify Approved → CloudFormation → smoke test
  smoke_test_endpoint.py       200 with key, 403 without, modelVersion check
  rollback.py                  previous approved version → redeploy → verify
  generate_broadcast_video.py  MP4 recap of the night
  aws_bootstrap.sh teardown.sh one-time setup and full cleanup
infra/                         CloudFormation: bootstrap, github_oidc, serving, bedrock_guardrail, approval_trigger
.github/workflows/             ci.yml (tests + gate), deploy_model.yml (separate CD)
data/                          election_sequence.csv (182 rows), training/train.csv, test.csv
deliverables/                  proposal, technical note (+PDF), demo script, evidence template
evidence/                      gate logs from local runs; add cloud screenshots here
tests/                         20 pytest tests
```

## Quick start (offline, no AWS needed)

Python 3.11 to 3.14 (tested on 3.14.6 and 3.13).

Windows PowerShell with Python 3.14:

```powershell
git clone https://github.com/RathnayakaRMYR268485K/keyracealert
cd keyracealert
py -3.14 -m venv .venv
# if activation is blocked: Set-ExecutionPolicy -Scope CurrentUser RemoteSigned
.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
streamlit run app.py
```

macOS / Linux, plus the checks:

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
python scripts/prepare_full_dataset.py          # optional: data/election_sequence.csv is committed
python ml_pipeline/local_eval_test.py           # PASS  -> exit 0
python ml_pipeline/local_eval_test.py --simulate-bad-model   # REJECT -> exit 1
pytest -q
streamlit run app.py
```

Without a `.env`, the desk serves the locally trained model behind a local API-key gateway and
uses a deterministic **mock Bedrock**; every badge says so (`local gateway`, `MOCK_BEDROCK`).

Broadcast video from the command line:

```bash
python scripts/generate_broadcast_video.py --limit 15   # output/election_2024_cnn_broadcast_preview.mp4
python scripts/generate_broadcast_video.py              # output/election_2024_cnn_broadcast.mp4 (182 results)
```

`prepare_full_dataset.py` builds the sequence from the real 2024 results in
`data/raw/adaderana_presidential_2024_divisions.csv`. Use `--source other.csv` for another
approved CSV, or `--synthetic` for the offline generator. It validates 182 rows, 22 districts
and the per-district result counts.

## AWS runbook (end to end)

Estimated cost for one evidence run: well under **USD 5** (a few minutes of `ml.m5.large`
training and `ml.t3.medium` processing, a serverless endpoint billed per request, a few hundred
Bedrock Haiku calls). Run `scripts/teardown.sh` afterwards.

**0. Prerequisites.** AWS CLI v2 signed in (`aws configure sso` or a profile, never keys in the
repo), `AWS_REGION=us-east-1` (or your account's Region, see below), GitHub CLI optional. Claude
3 Haiku is retired; the default is Claude Haiku 4.5 through the `global.` cross-region inference
profile. Bedrock enables models on first use, but Anthropic models first need the one-time
**use case details** form: open Claude Haiku 4.5 in the Bedrock playground and submit it.

*Reference run (new free-plan account, Region `ap-south-1`):* bootstrap, pipeline
(`--train-on processing`), approval, GitHub CD with the authenticated smoke test, live Bedrock
briefing through guardrail version 3, and the rollback drill all ran in `ap-south-1`; the
`global.` Haiku 4.5 profile works from there. A new repo's GitHub OIDC subject carries
immutable IDs (`repo:Owner@123/repo@456:ref:refs/heads/main`); the deploy role trusts both forms.

**1. Bootstrap** (S3, SageMaker role, Model Package Group, GitHub OIDC role, Guardrail):

```bash
pip install -r requirements-pipeline.txt
GITHUB_REPOSITORY=<owner>/<repo> bash scripts/aws_bootstrap.sh
```

**2. GitHub configuration** (*Settings → Secrets and variables → Actions → Variables*):
`AWS_REGION`, `AWS_DEPLOY_ROLE_ARN` (= `GitHubDeployRoleArn`), `CFN_EXECUTION_ROLE_ARN`,
`SERVING_MODEL_ROLE_ARN`, all printed by the bootstrap script. These are ARNs, not secrets.

For automatic deployment on approval, create a fine-grained GitHub token limited to this repo
(*Contents: read and write*), store it in Secrets Manager and re-run the bootstrap:

```bash
aws secretsmanager create-secret --name election-desk/github-dispatch-token --secret-string '<token>'
GITHUB_REPOSITORY=<owner>/<repo> bash scripts/aws_bootstrap.sh
```

**3. Run the pipeline**, once with a good candidate and once with a bad one:

```bash
python scripts/run_sagemaker_pipeline.py --model-version v1 --wait
python scripts/run_sagemaker_pipeline.py --model-version v1-bad --simulate-bad-model --wait   # fails at RejectBelowThreshold
```

New AWS accounts (free plan) have two catches. Regional services only work in the Region chosen at sign-up
(set `AWS_REGION`, e.g. `ap-south-1`), and every CPU *training* instance quota starts at 0 (GPU ones sit at
"waiting for capacity"). Add `--train-on processing` to both commands: TrainModel then runs the same `train.py`
in an `ml.t3.medium` Processing job (quota 4 on new accounts) and writes the same `model.tar.gz`, so the gate,
registry and serving are unchanged. The reference run in `ap-south-1` used this mode.

**4. Review and approve** in SageMaker Studio (*Models → Registered models*) or:

```bash
python scripts/approve_model.py list
python scripts/approve_model.py approve <model-package-arn> --note "macro-F1 0.94, swing recall 0.93"
```

**5. Deployment (separate CD).** Approval → EventBridge → Lambda → `repository_dispatch` →
[`deploy_model.yml`](.github/workflows/deploy_model.yml). Without the token, run it manually:
*Actions → Deploy approved model (CD) → Run workflow* with the package ARN. The workflow checks the
status is `Approved`, deploys [`infra/serving.yaml`](infra/serving.yaml), waits for `InService`
and runs the smoke test.

**6. Point the desk at AWS** - copy `.env.example` to `.env`:

```bash
aws cloudformation describe-stacks --stack-name election-desk-serving --query 'Stacks[0].Outputs'
aws apigateway get-api-key --api-key <ApiKeyId> --include-value --query value --output text
```

Set `ML_INFERENCE_MODE=apigw`, `SAGEMAKER_API_URL`, `SAGEMAKER_API_KEY`, `USE_MOCK_BEDROCK=false`,
`BEDROCK_GUARDRAIL_ID`, `BEDROCK_GUARDRAIL_VERSION` (outputs of `election-desk-guardrail`), then
`streamlit run app.py`. (`ML_INFERENCE_MODE=sigv4` calls the endpoint directly with IAM.)

**7. Rollback drill (optional live).** Train and approve `v2`, let it deploy, then:

```bash
python scripts/rollback.py plan
python scripts/rollback.py execute --reject-current --via github
python scripts/smoke_test_endpoint.py --expect-version v1
```

**8. Capture evidence** listed in [`Demo_Submission_Evidence.md`](deliverables/Demo_Submission_Evidence.md).

**9. Tear down:** `bash scripts/teardown.sh`.

## Release criteria (why these numbers)

| Criterion | Threshold | Reason |
|---|---|---|
| Macro-F1 (both classes) | ≥ 0.80 | the classes are imbalanced; macro averaging stops a majority-class model from passing |
| Tight-Contest recall | ≥ 0.70 | missing a close race is the expensive error: the desk would under-cover a contested seat |
| Human approval | required | the registry gate is `PendingManualApproval`; CD refuses any other status |
| Post-deploy verification | 200 with key, 403 without, `modelVersion` matches | proves the approved version is what is serving, behind auth |

Current local results: good model macro-F1 **0.94**, swing recall **0.93** (PASS); simulated bad
model macro-F1 **0.53** (REJECT). See [`evidence/`](evidence).

## Safety controls (foundation model)

| Layer | Control | Code |
|---|---|---|
| Before the FM | Sri Lankan PII masking (NIC old/new, mobile/landline, e-mail, plates, names) | `backend/pii.py` |
| Prompt | numbers-only grounding, untrusted note in tags, neutrality rules | `backend/briefing_service.py` |
| Bedrock | Guardrail: content filters, denied topics (incitement, fraud claims, endorsement), PII + NIC regex | `infra/bedrock_guardrail.yaml` |
| After the FM | Pydantic schema, PII re-scan, unsafe-content filter, grounding (leader, share ±1 pp, ML label) | `backend/schemas.py`, `backend/output_safety.py` |
| Failure | 3 s / 12 s timeouts, retries, circuit breaker, deterministic fallback | `backend/bedrock_client.py`, `backend/briefing_service.py` |

## Attribution: reused code vs my own work

| Source | What was reused | How it was changed |
|---|---|---|
| [rav94/sagemaker-ai-signal-to-action-workshop](https://github.com/rav94/sagemaker-ai-signal-to-action-workshop) (MIT) | Raw-JSON SageMaker Pipeline pattern (Training → Processing with PropertyFile → Condition → RegisterModel / Fail) from `scripts/pipeline-definition.py`; approval-gated CD idea from `deploy-approved.yml`; GitHub OIDC role structure from `github-deploy-iam.yaml`; rollback concept | switched to the AWS-managed sklearn container (no custom image), two-metric gate with pipeline parameters, `SimulateBadModel` parameter, serverless endpoint behind API Gateway + API key, CloudFormation execution role, EventBridge auto-trigger |
| [rav94/ai-signal-insight-action-workshop](https://github.com/rav94/ai-signal-insight-action-workshop) (MIT) | Bedrock Converse request shape, guardrail metadata handling and mock-mode idea from `src/analyze/app.py`; `AWS::Bedrock::Guardrail` resource layout | Sri Lankan PII masking before the call, NIC regex in the guardrail, election denied topics, Pydantic schema, grounding checks, circuit breaker and deterministic fallback |
| **Own work** | everything else: the election use case, 182-result dataset generator and ingest, training data, features, Streamlit desk, District Portals, local API-key gateway, ML client (API key / SigV4), output safety layer, video generator, rollback script, approval trigger, tests, documentation | |

Generated with help from an AI coding assistant (Claude); all design decisions and results were
reviewed by the author.

## Data and privacy

- **Vote counts are the real final results** of the 2024 Presidential Election for all 160
  polling divisions and 22 postal results, as published by
  [Ada Derana](https://election.adaderana.lk/presidential-election-2024/) (raw file:
  `data/raw/adaderana_presidential_2024_divisions.csv`, collected 2026-12-20). National totals
  match the official result exactly: AKD 5,634,915 (42.31%), Sajith 4,363,035 (32.76%),
  Ranil 2,299,767 (17.27%), Namal 342,781 (2.57%). "Others" = valid votes minus the top four.
- **Release order is the real 2024 announcement sequence** from
  [`data/raw/release_order_2024.txt`](data/raw/release_order_2024.txt): #1 Ratnapura postal,
  #2 Hambantota postal, #3 Monaragala postal ... the 20 early postal results, then the divisions
  from #21 Nallur in the order they were announced. `prepare_full_dataset.py` matches each line
  to a result row (spelling differences such as *Haputhale* / *Haputale* are matched fuzzily,
  *Kandy - Kandy* = *Mahanuwara*). Three lines in the list (Pannala, Mahawewa, Rambewa) are not
  polling divisions in the results file, so the three rows the list does not name (Rakwana,
  Aranayake, Kegalle) are placed right after it as #180-#182. Vote counts are unchanged; only
  the announcement times are simulated.
- Every observer note contains **fabricated** names, NIC numbers, phone numbers and e-mails. No
  real personal data is used.
- No credentials are committed: `.env` is git-ignored, GitHub uses OIDC, the dispatch token lives
  in Secrets Manager, the local gateway key is random per run.
