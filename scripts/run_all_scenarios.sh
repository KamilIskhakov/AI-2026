#!/usr/bin/env bash
# Run 5 test scenarios; write logs to output/interview_log_1.json ... interview_log_5.json.
# Requires MISTRAL_API_KEY in env. Run from project root with PYTHONPATH=src.

set -e
cd "$(dirname "$0")/.."

export PYTHONPATH="${PYTHONPATH:-src}:src"
mkdir -p output

for n in 1 2 3 4 5; do
  echo "Running scenario $n..."
  python -m interview_coach \
    --scenario "scenarios/scenario_${n}.json" \
    --log-path "output/interview_log_${n}.json" \
    --agents-thoughts-path "output/interview_agents_thoughts_${n}.json"
done

echo "Done. Logs: output/interview_log_1.json ... output/interview_log_5.json"
