# Multi-Agent Interview Coach: run 5 soft-skill scenarios (Toxic Senior, Memory Loss, Student Manipulator, Molchun, Crisis Manager).
# Build from project root: docker build -f docker/Dockerfile -t interview-coach .
# Run: docker run --rm -e MISTRAL_API_KEY=<key> -v "$(pwd)/output:/app/output" interview-coach
# Or: ./docker/run_scenarios.sh [API_KEY]
# Logs: output/interview_log_scenario_*.json, output/interview_agents_thoughts_scenario_*.json

FROM python:3.12-slim

WORKDIR /app

COPY pyproject.toml README.md ./
COPY src/ ./src/
RUN pip install --no-cache-dir -e .

COPY scenarios/ ./scenarios/
COPY scripts/run_soft_scenarios.py ./scripts/

ENV PYTHONPATH=/app/src
RUN mkdir -p /app/output

CMD ["python", "scripts/run_soft_scenarios.py"]
