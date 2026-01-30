#!/usr/bin/env bash
# Run 5 soft-skill scenarios in Docker (Toxic Senior, Memory Loss, Student Manipulator, Molchun, Crisis Manager).
# API key from argument or MISTRAL_API_KEY env.
# From project root: ./docker/run_scenarios.sh
# Or: ./docker/run_scenarios.sh <MISTRAL_API_KEY>

set -e
cd "$(dirname "$0")/.."

IMAGE_NAME="${IMAGE_NAME:-interview-coach}"
KEY="${1:-$MISTRAL_API_KEY}"

if [ -z "$KEY" ]; then
  echo "Usage: $0 [MISTRAL_API_KEY]" >&2
  echo "  Or set MISTRAL_API_KEY in environment." >&2
  echo "  Or use docker-compose (reads .env): docker-compose -f docker/docker-compose.yml run --rm coach" >&2
  exit 1
fi

mkdir -p output
docker run --rm \
  -e MISTRAL_API_KEY="$KEY" \
  -v "$(pwd)/output:/app/output" \
  "$IMAGE_NAME"

echo "Logs: output/interview_log_scenario_*.json, output/interview_agents_thoughts_scenario_*.json"
