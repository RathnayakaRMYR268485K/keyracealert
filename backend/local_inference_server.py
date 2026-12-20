"""Local stand-in for "API Gateway (API key) -> Lambda -> SageMaker endpoint".

Serves the SAME inference.py handlers on http://127.0.0.1:<port>/predict and enforces an
x-api-key header exactly like API Gateway (403 {"message": "Forbidden"} without a valid key).
Used for offline development and the demo when the AWS stack has been torn down.

    python -m backend.local_inference_server   # standalone, prints the generated key
"""

from __future__ import annotations

import hmac
import json
import threading
import time
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
MODEL_DIR = ROOT / "artifacts" / "model"


def ensure_local_model() -> Path:
    if not (MODEL_DIR / "model.joblib").exists():
        from ml_pipeline.local_eval_test import run
        report = run(simulate_bad=False, model_dir=MODEL_DIR)
        if report["release_gate"]["decision"] != "PASS":
            raise RuntimeError("Local model failed the release gate; refusing to serve it")
    return MODEL_DIR


def make_handler(api_key: str, artefacts: dict):
    from ml_pipeline.code import inference

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, *args):  # keep the Streamlit console quiet
            pass

        def _send(self, code: int, body: dict) -> None:
            data = json.dumps(body).encode()
            self.send_response(code)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(data)))
            self.end_headers()
            self.wfile.write(data)

        def do_POST(self):  # noqa: N802
            if self.path != "/predict":
                return self._send(404, {"message": "Not Found"})
            supplied = self.headers.get("x-api-key", "")
            if not supplied or not hmac.compare_digest(supplied, api_key):
                return self._send(403, {"message": "Forbidden"})
            started = time.perf_counter()
            try:
                body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
                frame = inference.input_fn(body, "application/json")
                result = inference.predict_fn(frame, artefacts)
            except (ValueError, json.JSONDecodeError) as exc:
                return self._send(400, {"error": "invalid_features", "detail": str(exc)})
            pred = result["predictions"][0]
            self._send(200, {"label": pred["label"], "probability": pred["probability"],
                             "modelVersion": result["modelVersion"], "endpointName": "local-sklearn-endpoint",
                             "latencyMs": int((time.perf_counter() - started) * 1000)})

    return Handler


def start_server(api_key: str, port: int) -> ThreadingHTTPServer:
    from ml_pipeline.code import inference
    artefacts = inference.model_fn(ensure_local_model())
    server = ThreadingHTTPServer(("127.0.0.1", port), make_handler(api_key, artefacts))
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return server


if __name__ == "__main__":
    import secrets
    key = secrets.token_urlsafe(24)
    srv = start_server(key, 8765)
    print(f"Serving on http://127.0.0.1:8765/predict  x-api-key: {key}")
    threading.Event().wait()
