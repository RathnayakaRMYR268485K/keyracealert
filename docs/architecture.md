# Architecture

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

**Request path on every result arrival**

1. The desk computes 5 features from the result row and calls `/predict` with an API key (or SigV4).
2. API Gateway rejects calls without a valid key (403). The Lambda proxy validates the payload and
   invokes the serverless endpoint, which returns `label`, `probability` and `modelVersion`.
3. The observer note is PII-masked locally, then sent with the official numbers and the ML label to
   Bedrock (Converse + Guardrail). The JSON output is validated by Pydantic, re-scanned for PII and
   unsafe content and checked against the official numbers before it is shown.
4. Any dependency failure, guardrail intervention or validation failure produces a deterministic,
   schema-valid summary from the numbers alone (graceful degradation).
