# SPDX-License-Identifier: GPL-3.0-only — additional terms in NOTICE
"""The web framework, as installed from vedetta/requirements.txt, answers a request. fastapi pulls in opentelemetry-api without a fixed version, and calls it on every
request; opentelemetry-api 1.46.0 changed the call, so every request of every page and API answered 500 (TypeError in get_logger) while the app started fine.
requirements.txt pins it; this test fails whenever the installed framework and what it pulls in no longer work together, before an image is built."""
import sys

from fastapi import FastAPI
from fastapi.testclient import TestClient

app = FastAPI()


@app.get("/ping")
def ping() -> dict:
    return {"ok": True}


response = TestClient(app, raise_server_exceptions=False).get("/ping")
if response.status_code != 200 or response.json() != {"ok": True}:
    print("FAILED: a plain route answered %d %r" % (response.status_code, response.text[:200]))
    sys.exit(1)
print("OK: the framework answers a request")
