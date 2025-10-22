#!/usr/bin/env bash
set -euo pipefail

export PYTHONPATH="${PYTHONPATH:-.}"
alembic upgrade head
uvicorn src.instagram_service:app --reload --host "${API_HOST:-0.0.0.0}" --port "${API_PORT:-8000}"
