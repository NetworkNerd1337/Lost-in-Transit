#!/usr/bin/env bash
# Start the SwiftParcel order API on 127.0.0.1:8000, outside Docker.
# Run this from the repo root, after Lab 00 created the virtualenv.
# The API alone is enough for the health and listing endpoints;
# the full pipeline — broker plus workers — comes from
# `docker compose up -d`. See Lab 00.
set -euo pipefail
cd "$(dirname "$0")"

if [ ! -d .venv ]; then
  echo "No .venv found. Do Lab 00 first: python3 -m venv .venv && .venv/bin/pip install -r requirements.txt" >&2
  exit 1
fi

.venv/bin/python -m uvicorn swiftparcel.api:app --host 127.0.0.1 --port 8000
